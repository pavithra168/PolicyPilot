import json
from pathlib import Path
from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter

# Folders
DATA_DIR = Path("data")
OUTPUT_FILE = DATA_DIR / "chunks.json"

# 1. Assign security "stickers" (RBAC roles) based on the filename
# Customize these rules for your own sample PDFs!
def get_allowed_roles(filename: str) -> list[str]:
    name = filename.lower()
    if "hr" in name or "salary" in name:
        return ["hr_admin", "executive"]
    if "legal" in name or "contract" in name:
        return ["legal", "executive"]
    # Default: everyone in the company can read it
    return ["employee", "hr_admin", "legal", "executive"]


def ingest_pdfs() -> None:
    pdf_files = list(DATA_DIR.glob("*.pdf"))
    if not pdf_files:
        print("No PDF files found in the 'data/' folder. Drop 1-3 sample PDFs there and run again!")
        return

    # 2. Set up the paragraph chopper (chunks of ~600 chars with 100-char overlap)
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=600,
        chunk_overlap=100,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    all_chunks = []

    for pdf_path in pdf_files:
        print(f"Reading: {pdf_path.name}...")
        reader = PdfReader(pdf_path)
        allowed_roles = get_allowed_roles(pdf_path.name)

        # Read page by page so we can keep the exact page number for citations
        for page_num, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if not text:
                continue

            pieces = splitter.split_text(text)
            for idx, piece in enumerate(pieces, start=1):
                all_chunks.append({
                    "chunk_id": f"{pdf_path.stem}_p{page_num}_c{idx}",
                    "doc_id": pdf_path.name,
                    "page": page_num,
                    "allowed_roles": allowed_roles,
                    "text": piece,
                })

    # 3. Save all chopped paragraphs to data/chunks.json (so you can inspect them right now)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(all_chunks, f, indent=2, ensure_ascii=False)

    print(f"\nDone! Saved {len(all_chunks)} chunks to {OUTPUT_FILE}")


if __name__ == "__main__":
    ingest_pdfs()