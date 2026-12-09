import unittest
from check import check_html, check_files

BASE = """<html><head><style>x</style></head><body>
<h1>Title</h1>
<!-- EDITABLE:tickets -->
<p class="lead">Old text <a href="https://a.example">link</a></p>
<!-- /EDITABLE:tickets -->
<footer class="footer">f</footer>
</body></html>"""


def region(inner):
    return BASE.replace('<p class="lead">Old text <a href="https://a.example">link</a></p>', inner)


class TestHtml(unittest.TestCase):
    def test_unchanged_passes(self):
        self.assertEqual(check_html(BASE, BASE), [])

    def test_text_edit_inside_region_passes(self):
        self.assertEqual(check_html(BASE, region('<p class="lead">New text, new date</p><p>Another</p>')), [])

    def test_edit_outside_region_fails(self):
        self.assertTrue(check_html(BASE, BASE.replace('<h1>Title</h1>', '<h1>Hacked</h1>')))

    def test_removing_marker_fails(self):
        self.assertTrue(check_html(BASE, BASE.replace('<!-- /EDITABLE:tickets -->', '')))

    def test_script_inside_region_fails(self):
        self.assertTrue(check_html(BASE, region('<script>alert(1)</script>')))

    def test_inline_style_fails(self):
        self.assertTrue(check_html(BASE, region('<p style="color:red">x</p>')))

    def test_event_handler_fails(self):
        self.assertTrue(check_html(BASE, region('<p onclick="x()">x</p>')))

    def test_javascript_link_fails(self):
        self.assertTrue(check_html(BASE, region('<a href="javascript:x()">x</a>')))

    def test_new_class_fails(self):
        self.assertTrue(check_html(BASE, region('<p class="giant-red">x</p>')))

    def test_new_tag_fails(self):
        self.assertTrue(check_html(BASE, region('<table><tr><td>x</td></tr></table>')))

    def test_non_https_link_fails(self):
        self.assertTrue(check_html(BASE, region('<a href="http://a.example">x</a>')))


class TestFiles(unittest.TestCase):
    def test_only_index_passes(self):
        self.assertEqual(check_files(['index.html']), [])

    def test_stylesheet_fails(self):
        self.assertTrue(check_files(['index.html', 'style.css']))


if __name__ == '__main__':
    unittest.main()
