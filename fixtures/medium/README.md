# Synthetic Medium DOM pilot

This original fixture is not a captured Medium page and includes no publisher
prose or downloaded media. It expresses the legacy Medium figure behavior with
the shared `element.retain` operation: retain the last image and caption while
discarding figure wrappers and thumbnail content. The narrow `preserve` rule
keeps the retained figure/image through default cleaner heuristics; final
sanitization remains active.

It is a bounded runtime pilot, not evidence that current Medium markup is
qualified. Fresh capture and broader migration belong to a later cohort.
