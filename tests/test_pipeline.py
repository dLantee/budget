from budget.analysis.pipeline import build_dataset, rebuild_dataset

RAW_CSV = (
    '"2026-01-02","STARBUCKS #1","5.00",,"100.00"\n'
    '"2026-01-03","COSTCO WHOLESAL","50.00",,"50.00"\n'
)


def _make_raw(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "2026.01_debit.csv").write_text(RAW_CSV)
    return tmp_path


def test_build_dataset_uses_default_keywords(tmp_path):
    data_folder = _make_raw(tmp_path)
    df = build_dataset(data_folder)
    cats = dict(zip(df["description"], df["category"]))
    assert cats["STARBUCKS #1"] == "DineOut"
    assert cats["COSTCO WHOLESAL"] == "Grocery"


def test_build_dataset_respects_custom_keyword_map(tmp_path):
    data_folder = _make_raw(tmp_path)
    kw = {"Coffee": ["STARBUCKS"]}  # COSTCO not mapped -> Misc
    df = build_dataset(data_folder, keyword_map=kw)
    cats = dict(zip(df["description"], df["category"]))
    assert cats["STARBUCKS #1"] == "Coffee"
    assert cats["COSTCO WHOLESAL"] == "Misc"


def test_rebuild_recategorizes_existing_edited(tmp_path):
    data_folder = _make_raw(tmp_path)
    # first build with defaults -> STARBUCKS is DineOut, written into edited/
    build_dataset(data_folder)
    # plain rebuild with new keywords must overwrite the stale edited categories
    df = rebuild_dataset(data_folder, keyword_map={"Coffee": ["STARBUCKS"]})
    cats = dict(zip(df["description"], df["category"]))
    assert cats["STARBUCKS #1"] == "Coffee"
