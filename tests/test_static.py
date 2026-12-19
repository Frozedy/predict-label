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


def test_arabic_generic_links_and_alts_are_detected():
    page = """<html lang="ar" dir="rtl"><body>
      <a href="/a">اضغط هنا</a> <a href="/b">المزيد</a> <a href="/c">طلب شهادة الميلاد</a> <a href="/d">en savoir plus</a>
      <img src="x.png" alt="صورة"> <img src="y.png" alt="شعار وزارة الصحة">
    </body></html>"""
    f = extract_static(page)
    assert f["generic_link_ratio"] == 3 / 4
    assert f["img_alt_generic_ratio"] == 1 / 2


def test_counts_are_log_scaled_for_the_model():
    import math
    from predictlabel.features.schema import encode, NUMERIC_FEATURES
    raw = {k: 0.0 for k in NUMERIC_FEATURES}
    raw.update(duplicate_ids=19, input_label_ratio=0.5)
    row = encode(raw)
    assert row["duplicate_ids"] == math.log1p(19)
    assert row["input_label_ratio"] == 0.5  # ratios stay linear
