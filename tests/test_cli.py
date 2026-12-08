from pypdf import PdfReader

from docscan.cli import main
from synthetic import make_document_photo


def test_recursive_reverse_pdf_matches_dry_run(tmp_path, capsys):
    photos = tmp_path / "photos"
    portrait = make_document_photo(photos / "2.jpg")
    landscape = make_document_photo(photos / "nested" / "10.jpg", landscape=True)
    pdf = tmp_path / "scan.pdf"
    args = [str(photos), "-o", str(pdf), "--recursive", "--reverse", "--dpi", "72"]
    assert main([*args, "--dry-run"]) == 0
    assert capsys.readouterr().out.splitlines() == [f"001  {landscape}", f"002  {portrait}"]

    assert main(args) == 0
    pages = PdfReader(pdf).pages
    assert [p.mediabox.width > p.mediabox.height for p in pages] == [True, False]


def test_default_preview_cannot_overwrite_input(tmp_path, capsys):
    photo = tmp_path / "scan_preview.jpg"
    photo.write_bytes(b"original")
    pdf = tmp_path / "scan.pdf"
    assert main([str(tmp_path), "-o", str(pdf), "--force"]) == 2
    assert "输出路径与输入图片重合" in capsys.readouterr().err
    assert photo.read_bytes() == b"original"
    assert not pdf.exists()
