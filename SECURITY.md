# Security Policy

## Reporting a vulnerability

Please report security issues privately through GitHub Security Advisories
("Report a vulnerability" on the repository Security tab) instead of a
public issue. Do not attach real tender or bid documents to any report —
use short fictional snippets.

## Security model

TenderGuard-CN is designed to run fully offline:

- The core checks make **no network calls**, upload nothing, and need no
  API key or account.
- Documents are parsed locally. Optional parsers (PyMuPDF, python-docx,
  openpyxl) only read the file you point the tool at.
- Reports contain extracted values and evidence lines from your document.
  Store and share reports with the same care as the document itself.
- The repository `.gitignore` excludes PDF/DOCX/XLSX files and report
  directories so real documents are not committed by accident.

## Supported versions

The latest release on the `main` branch is supported. Fixes land there
first.
