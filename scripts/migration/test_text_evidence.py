import unittest

from text_evidence import normalized_fragment_text


class TextEvidenceTests(unittest.TestCase):
    def test_inline_boundaries_do_not_invent_spaces(self):
        self.assertEqual(normalized_fragment_text("<p>A<b>B</b><a href='/c'>C</a>D</p>"), "ABCD")
        self.assertEqual(normalized_fragment_text("<p>A <em>B</em> C</p>"), "A B C")

    def test_blocks_breaks_and_cells_are_separated(self):
        self.assertEqual(normalized_fragment_text("<p>A</p><p>B<br>C</p>"), "A B C")
        self.assertEqual(normalized_fragment_text("<table><tr><td>A</td><td>B</td></tr></table>"), "A B")

    def test_fragment_and_rendered_markdown_html_compare_equally(self):
        source = "<p><sup><a href='#n'><span>Note</span></a></sup> <a href='/x'><em>Text</em></a>.</p>"
        rendered = "<p><a href='#n'>Note</a> <a href='/x'><em>Text</em></a>.</p>"
        self.assertEqual(normalized_fragment_text(source), normalized_fragment_text(rendered))
        self.assertEqual(normalized_fragment_text(source), "Note Text.")

    def test_literal_markup_and_entities_remain_text(self):
        self.assertEqual(normalized_fragment_text("<p>&lt;img src=x&gt; &amp;amp;</p>"), "<img src=x> &amp;")

    def test_script_style_and_template_are_not_prose(self):
        self.assertEqual(normalized_fragment_text("<p>Body<script>bad()</script><style>bad</style><template><p>hidden</p></template>text</p>"), "Bodytext")

    def test_not_an_article_selector_or_css_renderer(self):
        self.assertEqual(normalized_fragment_text("<nav>Menu</nav><p>Body</p>"), "Menu Body")
        self.assertEqual(normalized_fragment_text('<span style="display:none">Hidden</span>'), "Hidden")


if __name__ == "__main__":
    unittest.main()
