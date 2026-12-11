from io import BytesIO
from zipfile import ZipFile

from docx import Document

from local_meeting_ai.application.word_export import FONT, WORD_MIME


def test_docx_export_is_native_word_with_chinese_font_and_structured_content(client):
    content = "## 會議決議\n\n保留 **重要事項**及 *後續工作*。\n\n1. 第一項\n2. 第二項\n\n"
    content += "| 負責人 | 工作 |\n|---|---|\n| 小明 | 完成報告 |\n\n[來源](https://example.com)"
    response = client.post(
        "/api/exports/docx",
        json={
            "title": "氣候會議紀錄",
            "content": content,
            "markdown": True,
        },
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == WORD_MIME
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-disposition"].endswith('filename="meet2notes.docx"')
    assert response.content.startswith(b"PK")
    with ZipFile(BytesIO(response.content)) as archive:
        xml = archive.read("word/document.xml").decode()
        styles = archive.read("word/styles.xml").decode()
        assert "氣候會議紀錄" in xml and "會議決議" in xml
        assert 'w:val="Heading2"' in xml and "w:tbl" in xml and "w:numPr" in xml
        assert f'w:eastAsia="{FONT}"' in styles
        assert f'w:ascii="{FONT}"' in styles
        assert "w:altChunk" not in xml
        assert "https://example.com" in archive.read("word/_rels/document.xml.rels").decode()
    document = Document(BytesIO(response.content))
    assert document.tables[0].cell(1, 0).text == "小明"
    assert any(run.bold and run.text == "重要事項" for p in document.paragraphs for run in p.runs)


def test_plain_transcript_docx_does_not_interpret_markdown_or_html(client):
    response = client.post(
        "/api/exports/docx",
        json={
            "title": "Transcript",
            "content": "[00:01] A: **literal**\n<script>text</script>",
            "markdown": False,
        },
    )
    assert response.status_code == 200
    document = Document(BytesIO(response.content))
    assert document.paragraphs[1].text == "[00:01] A: **literal**"
    assert document.paragraphs[2].text == "<script>text</script>"


def test_docx_export_does_not_fetch_external_images_and_rejects_empty_content(client):
    response = client.post(
        "/api/exports/docx",
        json={
            "title": "Safe",
            "content": "![remote image](https://example.com/tracking.png)",
        },
    )
    with ZipFile(BytesIO(response.content)) as archive:
        assert not any(name.startswith("word/media/") for name in archive.namelist())
    assert (
        client.post("/api/exports/docx", json={"title": "Empty", "content": ""}).status_code == 422
    )
