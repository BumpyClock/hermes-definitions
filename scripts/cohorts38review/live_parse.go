package main

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"net/http"
	"os"
	"strings"
	"time"

	"github.com/BumpyClock/hermes"
	"github.com/PuerkitoBio/goquery"
)

type paragraph struct {
	SHA256  string `json:"sha256"`
	Length  int    `json:"length"`
	Present bool   `json:"present"`
}

type paragraphs struct {
	Count  int       `json:"count"`
	First  paragraph `json:"first"`
	Middle paragraph `json:"middle"`
	Last   paragraph `json:"last"`
}

type resultMetrics struct {
	Title            string     `json:"title"`
	AuthorPresent    bool       `json:"author_present"`
	DatePresent      bool       `json:"date_present"`
	LeadImagePresent bool       `json:"lead_image_present"`
	ContentBytes     int        `json:"content_bytes"`
	WordCount        int        `json:"word_count"`
	Nonempty         bool       `json:"nonempty"`
	Paragraphs       paragraphs `json:"paragraphs"`
}

type parserMetrics struct {
	HTML     resultMetrics `json:"html"`
	Markdown resultMetrics `json:"markdown"`
	Text     resultMetrics `json:"text"`
}

func main() {
	definitions := flag.String("definitions", "", "directory containing the explicit current YAML definition")
	legacyDefinitions := flag.String("legacy-definitions", "", "directory containing the explicit legacy YAML definition")
	url := flag.String("url", "", "public article URL")
	htmlPath := flag.String("html", "", "synthetic HTML fixture to parse instead of fetching")
	id := flag.String("id", "", "registry identifier")
	selectors := flag.String("selectors", "", "comma-separated selectors to record")
	clutter := flag.String("clutter", "", "comma-separated clutter selectors to record")
	flag.Parse()
	if *definitions == "" || *legacyDefinitions == "" || *url == "" || *id == "" {
		flag.Usage()
		os.Exit(2)
	}

	body, status, finalURL, err := acquire(*url, *htmlPath)
	if err != nil {
		fail(err)
	}

	document, err := goquery.NewDocumentFromReader(strings.NewReader(string(body)))
	if err != nil {
		fail(err)
	}
	sourceParagraphs := collectParagraphs(document.Find("article p"))
	if sourceParagraphs.Count == 0 {
		sourceParagraphs = collectParagraphs(document.Find("main p"))
	}
	if sourceParagraphs.Count == 0 {
		sourceParagraphs = collectParagraphs(document.Find("p"))
	}
	selectorSignals := counts(document, *selectors)
	clutterSignals := counts(document, *clutter)

	current, err := load(*definitions)
	if err != nil {
		fail(err)
	}
	legacy, err := load(*legacyDefinitions)
	if err != nil {
		fail(err)
	}
	currentMetrics, err := parse(current, string(body), *url)
	if err != nil {
		fail(err)
	}
	legacyMetrics, err := parse(legacy, string(body), *url)
	if err != nil {
		fail(err)
	}

	sum := sha256.Sum256(body)
	output := map[string]any{
		"id": *id,
		"freshattempt": map[string]any{
			"source_url":             *url,
			"final_url":              finalURL,
			"http_status":            status,
			"bytes":                  len(body),
			"html_sha256":            hex.EncodeToString(sum[:]),
			"attempted_at":           time.Now().UTC().Format("2006-01-02"),
			"response_body_retained": false,
			"title_seen":             clean(document.Find("title").First().Text()),
		},
		"source_observation": map[string]any{
			"paragraphs":       sourceParagraphs,
			"selector_signals": selectorSignals,
			"clutter_signals":  clutterSignals,
		},
		"current_parser": currentMetrics,
		"legacy_parser":  legacyMetrics,
	}
	if err := json.NewEncoder(os.Stdout).Encode(output); err != nil {
		fail(err)
	}
}

func acquire(url, htmlPath string) ([]byte, int, string, error) {
	if htmlPath != "" {
		body, err := os.ReadFile(htmlPath)
		return body, 0, url, err
	}
	request, err := http.NewRequestWithContext(context.Background(), http.MethodGet, url, nil)
	if err != nil {
		return nil, 0, "", err
	}
	request.Header.Set("User-Agent", "HermesEvidenceReview/1.0 (+https://github.com/BumpyClock/hermes)")
	response, err := (&http.Client{Timeout: 30 * time.Second}).Do(request)
	if err != nil {
		return nil, 0, "", err
	}
	defer response.Body.Close()
	body, err := io.ReadAll(io.LimitReader(response.Body, 2<<20))
	if err != nil {
		return nil, 0, "", err
	}
	return body, response.StatusCode, response.Request.URL.String(), nil
}

func load(directory string) (*hermes.Definitions, error) {
	return hermes.LoadDefinitions(directory)
}

func parse(definitions *hermes.Definitions, body, url string) (parserMetrics, error) {
	var output parserMetrics
	for _, item := range []struct {
		name string
		set  *resultMetrics
	}{
		{"html", &output.HTML},
		{"markdown", &output.Markdown},
		{"text", &output.Text},
	} {
		client := hermes.New(hermes.WithDefinitions(definitions), hermes.WithContentType(item.name))
		result, err := client.ParseHTML(context.Background(), body, url)
		if err != nil {
			return output, err
		}
		*item.set = metrics(result)
	}
	return output, nil
}

func metrics(result *hermes.Result) resultMetrics {
	paragraphs := paragraphs{}
	if document, err := goquery.NewDocumentFromReader(strings.NewReader(result.Content)); err == nil {
		paragraphs = collectParagraphs(document.Find("p"))
	}
	return resultMetrics{
		Title: result.Title, AuthorPresent: result.Author != "", DatePresent: result.DatePublished != nil,
		LeadImagePresent: result.LeadImageURL != "", ContentBytes: len(result.Content), WordCount: result.WordCount,
		Nonempty: result.Content != "", Paragraphs: paragraphs,
	}
}

func counts(document *goquery.Document, raw string) map[string]int {
	result := map[string]int{}
	for _, selector := range strings.Split(raw, ",") {
		selector = strings.TrimSpace(selector)
		if selector != "" {
			result[selector] = document.Find(selector).Length()
		}
	}
	return result
}

func collectParagraphs(selection *goquery.Selection) paragraphs {
	values := make([]string, 0, selection.Length())
	selection.Each(func(_ int, node *goquery.Selection) {
		if text := clean(node.Text()); text != "" {
			values = append(values, text)
		}
	})
	output := paragraphs{Count: len(values)}
	if len(values) == 0 {
		return output
	}
	output.First = fingerprint(values[0])
	output.Middle = fingerprint(values[len(values)/2])
	output.Last = fingerprint(values[len(values)-1])
	return output
}

func fingerprint(value string) paragraph {
	sum := sha256.Sum256([]byte(value))
	return paragraph{SHA256: hex.EncodeToString(sum[:]), Length: len(value), Present: true}
}

func clean(value string) string {
	return strings.Join(strings.Fields(value), " ")
}

func fail(err error) {
	fmt.Fprintln(os.Stderr, err)
	os.Exit(1)
}
