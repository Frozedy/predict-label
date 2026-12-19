from predictlabel.extractors.static import detect_framework, extract_static


def test_good_page_has_no_static_defects(html):
    f = extract_static(html("good.html"))
    assert f["img_alt_missing_ratio"] == 0
    assert f["input_label_ratio"] == 1
    assert f["heading_skips"] == 0
    assert f["single_h1"] == 1
    assert f["has_lang"] == 1 and f["has_title"] == 1
    assert f["skip_link"] == 1
    assert f["landmarks"] >= 3
    assert f["duplicate_ids"] == 0


def test_bad_page_defects_are_counted(html):
    f = extract_static(html("bad.html"))
    assert f["img_alt_missing_ratio"] == 2 / 3
    assert f["img_alt_generic_ratio"] == 1 / 3
    assert f["input_label_ratio"] == 0
    assert f["heading_skips"] == 2
    assert f["has_lang"] == 0 and f["has_title"] == 0
    assert f["duplicate_ids"] == 1
    assert f["positive_tabindex"] == 1
    assert f["generic_link_ratio"] == 0.5
    assert f["empty_link_ratio"] == 0.5
    assert f["unnamed_button_ratio"] == 1
    assert f["table_header_ratio"] == 0
    assert f["iframe_untitled_ratio"] == 1


def test_label_variants_are_accepted():
    page = """<html><body>
      <label>Nom <input type="text"></label>
      <input type="text" aria-label="Prénom">
      <span id="l">Ville</span><input type="text" aria-labelledby="l">
      <input type="hidden" name="token">
      <input type="text">
    </body></html>"""
    assert extract_static(page)["input_label_ratio"] == 3 / 4


def test_framework_detection():
    assert detect_framework('<link href="/wp-content/style.css">') == "wordpress"
    assert detect_framework('<app-root ng-version="17"></app-root>') == "angular"
    assert detect_framework("<p>plain</p>") == "none"
