import io

try:
    from langchain.docstore.document import Document
except ImportError:
    class Document:
        def __init__(self, page_content: str, metadata: dict = None):
            self.page_content = page_content
            self.metadata = metadata or {}
        def __repr__(self):
            return f"Document(page_content='{self.page_content[:30]}...', metadata={self.metadata})"


def _extract_pdf(stream: io.BytesIO, file_name: str) -> list[Document]:
    import pypdf

    return [
        Document(
            page_content=page.extract_text() or "",
            metadata={"source": file_name, "element_type": "text", "page_number": number},
        )
        for number, page in enumerate(pypdf.PdfReader(stream).pages, start=1)
    ]


def _extract_docx(stream: io.BytesIO, file_name: str) -> list[Document]:
    """Reads paragraphs and tables in document order."""
    import docx
    from docx.table import Table

    documents = []
    for block in docx.Document(stream).iter_inner_content():
        if isinstance(block, Table):
            rows = [" | ".join(cell.text.strip() for cell in row.cells) for row in block.rows]
            text, kind = "Table:\n" + "\n".join(rows), "Table"
        else:
            text, kind = block.text, "text"
        documents.append(
            Document(page_content=text, metadata={"source": file_name, "element_type": kind, "page_number": -1})
        )
    return documents


def _extract_txt(stream: io.BytesIO, file_name: str) -> list[Document]:
    raw = stream.read()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw.decode("utf-16", errors="ignore")
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="ignore")
    return [Document(page_content=text, metadata={"source": file_name, "element_type": "raw_text", "page_number": 1})]


def _extract_unstructured(stream: io.BytesIO, file_name: str) -> list[Document]:
    """Used for legacy .doc files (needs LibreOffice on the host)."""
    from unstructured.partition.auto import partition

    return [
        Document(
            page_content=str(element.text),
            metadata={
                "source": file_name,
                "element_type": element.category,
                "page_number": getattr(element.metadata, "page_number", None) or -1,
            },
        )
        for element in partition(file=stream, metadata_filename=file_name, strategy="fast")
    ]


_EXTRACTORS = {".pdf": _extract_pdf, ".docx": _extract_docx, ".txt": _extract_txt}


def extract_elements_from_stream(file_stream: io.BytesIO, file_name: str) -> list[Document]:
    """
    Extracts text and tables from uploaded file bytes.
    Returns an empty list if the file cannot be read, never raw binary.
    """
    extension = "." + file_name.lower().rsplit(".", 1)[-1]
    extractor = _EXTRACTORS.get(extension, _extract_unstructured)
    file_stream.seek(0)
    try:
        return [d for d in extractor(file_stream, file_name) if d.page_content.strip()]
    except Exception as e:
        print(f"[Document Service] Could not read '{extension}' file: {e}")
        return []
