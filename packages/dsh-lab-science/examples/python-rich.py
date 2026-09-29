from IPython.display import display,HTML,SVG
display(HTML("<img src=https://example.invalid/leak><script>alert(1)</script>"));display(SVG("<svg xmlns=\"http://www.w3.org/2000/svg\"><script>alert(1)</script></svg>"))
