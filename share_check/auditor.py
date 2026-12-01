"""Core local pre-deposit SHARE 2.0 readiness auditor (zero external dependencies)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Any

AUDIT_RUBRIC_VERSION = "2.0.0-predeposit-local"
POINTS_PER_SIGNAL = 4

_SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    ".venv",
    "venv",
    ".tox",
    ".DS_Store",
}

_DOC_FILENAMES = {
    "readme",
    "readme.md",
    "readme.txt",
    "readme.rst",
    "data_dictionary.md",
    "data_dictionary.csv",
    "data_dictionary.txt",
    "codebook.md",
    "codebook.csv",
    "codebook.txt",
    "changes",
    "changes.md",
}

_CODE_EXTS = {
    ".py",
    ".r",
    ".rmd",
    ".qmd",
    ".ipynb",
    ".jl",
    ".m",
    ".sh",
    ".bash",
    ".zsh",
    ".sql",
    ".nf",
    ".smk",
    ".cwl",
    ".wdl",
    ".cpp",
    ".c",
    ".rs",
    ".js",
    ".ts",
}

_MANIFEST_FILENAMES = {
    "datapackage.json",
    "ro-crate-metadata.json",
    "manifest.json",
    "manifest.txt",
    "manifest.csv",
    "manifest.tsv",
    "checksums.txt",
    "sha256sums",
    "sha256sums.txt",
    "md5sums",
    "md5sums.txt",
    "bag-info.txt",
    "manifest-sha256.txt",
    "dataset_description.json",
    "codemeta.json",
}

_OPEN_DATA_EXTS = {
    ".csv",
    ".tsv",
    ".txt",
    ".json",
    ".jsonl",
    ".ndjson",
    ".parquet",
    ".feather",
    ".arrow",
    ".xml",
    ".yaml",
    ".yml",
    ".h5",
    ".hdf5",
    ".nc",
    ".zarr",
    ".nii",
    ".gz",
    ".nwb",
    ".tif",
    ".tiff",
    ".png",
    ".svg",
    ".webp",
    ".wav",
    ".flac",
    ".fasta",
    ".fa",
    ".fastq",
    ".fq",
    ".vcf",
    ".bed",
    ".gff",
    ".gtf",
    ".bam",
    ".cram",
    ".edf",
    ".bdf",
    ".fif",
    ".sqlite",
    ".db",
    ".duckdb",
    ".geojson",
    ".gpkg",
    ".md",
    ".rst",
    ".html",
    ".pdf",
    ".cff",
}

_PROPRIETARY_DATA_EXTS = {
    ".xlsx",
    ".xls",
    ".xlsm",
    ".xlsb",
    ".sav",
    ".zsav",
    ".dta",
    ".sas7bdat",
    ".mat",
    ".pzfx",
    ".pzf",
    ".jmp",
    ".docx",
    ".doc",
    ".pptx",
    ".ppt",
    ".accdb",
    ".mdb",
    ".psd",
    ".ai",
    ".cdr",
    ".czi",
    ".nd2",
    ".lif",
}

_OPAQUE_ARCHIVE_EXTS = {".zip", ".rar", ".7z", ".tar", ".tgz", ".gz", ".bz2", ".xz"}

_GENERIC_NAME_RE = re.compile(
    r"^(?:"
    r"data\d*|file\d*|table\d*|sheet\d*|book\d*|doc\d*|document\d*|"
    r"untitled\d*|new[\s_-]*file\d*|temp\d*|tmp\d*|test\d*|"
    r"final(?:[\s_-]*(?:v?\d+|final|new|copy|edit|revised))+|"
    r"copy[\s_-]*of[\s_-]*.*|output\d*|results?\d*|img_?\d+|dsc_?\d+|screen[\s_-]*shot.*"
    r")$",
    re.IGNORECASE,
)

_PERMISSIVE_LICENSE_RE = re.compile(
    r"\b("
    r"CC0[\s-]*1\.0|CC[\s-]*BY[\s-]*4\.0|CC[\s-]*BY[\s-]*3\.0|CC[\s-]*BY[\s-]*SA|"
    r"Creative Commons Attribution(?: 4\.0| 3\.0)?|"
    r"MIT License|Apache License(?:,?\s*Version\s*2\.0)?|Apache-2\.0|"
    r"BSD-3-Clause|BSD-2-Clause|ISC License|Unlicense|Public Domain|ODC-By|PDDL"
    r")\b",
    re.IGNORECASE,
)

_RESTRICTIVE_LICENSE_RE = re.compile(
    r"\b(CC[\s-]*BY[\s-]*NC(?:[\s-]*SA|[\s-]*ND)?|CC[\s-]*BY[\s-]*ND|NonCommercial|NoDerivatives|All Rights Reserved)\b",
    re.IGNORECASE,
)

_ORCID_RE = re.compile(r"\b\d{4}-\d{4}-\d{4}-\d{3}[0-9X]\b")
_ROR_RE = re.compile(r"https?://ror\.org/[0-9a-z]{9}\b", re.IGNORECASE)
_DOI_RE = re.compile(r"\b10\.\d{4,9}/[-._;()/:A-Za-z0-9]+\b")
_GRANT_RE = re.compile(
    r"\b(?:"
    r"(?:R01|R21|R35|U01|U54|P01|P30|P50|K01|K08|K23|K99|F31|F32|T32|DP2|UL1)[A-Z]{2}\d{5,6}|"
    r"NSF[\s-]*(?:Award|Grant)?[\s#:-]*\d{6,8}|"
    r"(?:funding|funded by|supported by|grant(?:\s+number|\s+id)?|award(?:\s+number|\s+id)?)\s*[:\-]"
    r")",
    re.IGNORECASE,
)
_ETHICS_RE = re.compile(
    r"\b(?:IRB|IACUC|ethics\s+(?:approval|committee|statement)|informed\s+consent|de-?identif(?:ied|ication)|HIPAA|Helsinki|animal\s+care\s+and\s+use|protocol\s+(?:number|#)\s*[A-Za-z0-9-]+)\b",
    re.IGNORECASE,
)
_METHODS_RE = re.compile(
    r"(?:^#+\s*(?:methods?|methodology|protocol|experimental\s+design|data\s+collection|acquisition|processing)\b|\b(?:methods?\s*:|data\s+collection\s*:|protocol\s*:))",
    re.IGNORECASE | re.MULTILINE,
)
_GEO_RE = re.compile(
    r"\b(?:spatialCoverage|geographic(?:al)?\s+(?:coverage|location|region|coordinates)|latitude|longitude|bounding\s+box|study\s+site|location\s*:)\b",
    re.IGNORECASE,
)
_TEMPORAL_RE = re.compile(
    r"\b(?:temporalCoverage|date[_\s-]*range|collection[_\s-]*(?:dates?|period)|sampling[_\s-]*period|\b(?:19|20)\d{2}-\d{2}-\d{2}\s*(?:to|/|-)\s*(?:19|20)\d{2}-\d{2}-\d{2}\b)",
    re.IGNORECASE,
)
_ROLES_RE = re.compile(
    r"\b(?:CRediT|conceptualization|methodology|data\s+curation|formal\s+analysis|supervision|contributor\s+roles?|author\s+contributions?)\b",
    re.IGNORECASE,
)
_KEYWORDS_RE = re.compile(
    r"(?:^#+\s*(?:keywords?|subjects?|topics?|domains?)\b|^\s*(?:keywords?|subjects?)\s*:)",
    re.IGNORECASE | re.MULTILINE,
)
_REPO_URL_RE = re.compile(
    r"https?://(?:github\.com|gitlab\.com|bitbucket\.org|codeberg\.org|zenodo\.org|osf\.io|huggingface\.co)/[^\s)\"'>]+",
    re.IGNORECASE,
)
_STANDARD_RE = re.compile(
    r"\b(?:BIDS|BIDSVersion|RO-Crate|ro-crate-metadata\.json|Frictionless|datapackage\.json|NWB|Neurodata Without Borders|OME-TIFF|MIAME|MINSEQE|Darwin Core|EML|DataCite|DDI|CDISC|FHIR|DICOM|ISO\s*8601|FAIR)\b",
    re.IGNORECASE,
)
_SEMVER_RE = re.compile(r"\bv?\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?\b")


@dataclass(frozen=True)
class SignalSpec:
    signal_id: str
    bucket: str
    name: str
    local_evaluable: bool
    remediation: str


SIGNAL_SPECS: tuple[SignalSpec, ...] = (
    SignalSpec("S1", "S", "Geographic context", True, "Add geographic/spatial context (location, coordinates, or spatialCoverage) in README.md or metadata."),
    SignalSpec("S2", "S", "Temporal context", True, "Add data collection date range or temporalCoverage in README.md or metadata."),
    SignalSpec("S3", "S", "Contributor roles", True, "Document contributor roles (e.g., CRediT roles or Author Contributions) in README.md or metadata."),
    SignalSpec("S4", "S", "Subject classification", True, "Add keywords or subject tags in CITATION.cff, codemeta.json, datapackage.json, or README.md."),
    SignalSpec("S5", "S", "Ethical transparency", True, "Include an ethics/IRB/IACUC/consent or de-identification statement in README.md."),
    SignalSpec("H1", "H", "Methods documentation", True, "Add a Methods / Data Collection section describing how files were generated or processed."),
    SignalSpec("H2", "H", "Contributor persistent ID (ORCID)", True, "Add author ORCIDs (https://orcid.org/0000-...) in CITATION.cff, codemeta.json, or README.md."),
    SignalSpec("H3", "H", "Organization persistent ID (ROR)", True, "Add institutional ROR IDs (https://ror.org/...) in metadata or README.md."),
    SignalSpec("H4", "H", "References", True, "Cite relevant protocol, tool, or prior dataset DOIs in README.md or CITATION.cff."),
    SignalSpec("H5", "H", "Description quality", True, "Write a clear >= 150-word dataset overview in README.md explaining files, columns, and units."),
    SignalSpec("A1", "A", "Access status", False, "Assigned by the repository at deposit time (select Open Access or documented Controlled Access)."),
    SignalSpec("A2", "A", "License clarity", True, "Add a root LICENSE file or declare an SPDX license identifier in CITATION.cff / datapackage.json."),
    SignalSpec("A3", "A", "License permissiveness", True, "Use a permissive open license (CC0-1.0, CC-BY-4.0, MIT, Apache-2.0, or BSD-3-Clause) if data policy allows."),
    SignalSpec("A4", "A", "No embargo", False, "Assigned by the repository at deposit time (publish without an unnecessary embargo window)."),
    SignalSpec("A5", "A", "Format openness", True, "Export proprietary files (.xlsx, .sav, .mat, .pzfx) alongside open formats (.csv, .tsv, .json, .parquet, .tif)."),
    SignalSpec("R1", "R", "Documentation artifact", True, "Add a top-level README.md (and optionally a data_dictionary.csv / codebook.md)."),
    SignalSpec("R2", "R", "Analysis code", True, "Include reproducible analysis/processing scripts (.py, .R, .ipynb, .sh) or link a code repository."),
    SignalSpec("R3", "R", "Package manifest", True, "Run `share-check --init-metadata` to generate datapackage.json with SHA-256 file checksums."),
    SignalSpec("R4", "R", "Transparent packaging", True, "Avoid opaque single-blob archives (.zip/.rar/.7z) without unpacked files or a manifest listing contents."),
    SignalSpec("R5", "R", "Meaningful filenames", True, "Rename generic filenames (e.g., data1.csv, final_v2_new.csv, untitled.txt) to descriptive snake_case names."),
    SignalSpec("E1", "E", "Related publication", True, "Link the associated paper or preprint DOI in CITATION.cff or README.md."),
    SignalSpec("E2", "E", "Related data or software", True, "Link related code repositories or upstream/companion datasets (full https:// URLs)."),
    SignalSpec("E3", "E", "Funding metadata", True, "Document funding agency and grant/award numbers in README.md or metadata."),
    SignalSpec("E4", "E", "Version tracking", True, "Add a VERSION file, CHANGELOG.md, or semantic version field in CITATION.cff / datapackage.json."),
    SignalSpec("E5", "E", "Community standards", True, "Adopt or declare a community format/standard (e.g., RO-Crate, Frictionless DataPackage, BIDS, NWB, OME-TIFF)."),
)


@dataclass
class SignalAudit:
    signal_id: str
    bucket: str
    name: str
    state: str  # present | absent | source_missing | not_evaluable
    points: int
    evidence: str | None = None
    remediation: str | None = None


@dataclass
class AuditReport:
    target_path: str
    rubric_version: str
    generated_at: str
    file_count: int
    total_bytes: int
    share_score: int
    local_evaluable_ceiling: int
    bucket_scores: dict[str, int]
    signals: list[SignalAudit]
    inventory_sha256: str
    proprietary_files: list[str] = field(default_factory=list)
    generic_filenames: list[str] = field(default_factory=list)
    opaque_archives: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "tool": "share-check",
            "rubric_version": self.rubric_version,
            "generated_at": self.generated_at,
            "target_path": self.target_path,
            "summary": {
                "share_score": self.share_score,
                "max_score": 100,
                "local_evaluable_ceiling": self.local_evaluable_ceiling,
                "bucket_scores": self.bucket_scores,
                "file_count": self.file_count,
                "total_bytes": self.total_bytes,
                "inventory_sha256": self.inventory_sha256,
            },
            "diagnostics": {
                "proprietary_files": self.proprietary_files,
                "generic_filenames": self.generic_filenames,
                "opaque_archives": self.opaque_archives,
            },
            "signals": [asdict(s) for s in self.signals],
        }


def _iter_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for p in sorted(root.rglob("*")):
        if any(part in _SKIP_DIRS for part in p.relative_to(root).parts):
            continue
        if p.is_file():
            files.append(p)
    return files


def _read_text_safe(path: Path, max_bytes: int = 250_000) -> str:
    try:
        raw = path.read_bytes()[:max_bytes]
        return raw.decode("utf-8", errors="replace")
    except OSError:
        return ""


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_json_safe(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(_read_text_safe(path))
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def audit_directory(directory: str | Path) -> AuditReport:
    """Audit a local dataset directory against SHARE 2.0 deposit-time signals."""
    root = Path(directory).resolve()
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Target directory does not exist: {root}")

    files = _iter_files(root)
    rel_paths = [f.relative_to(root).as_posix() for f in files]
    total_bytes = sum(f.stat().st_size for f in files)

    # Deterministic directory inventory digest (filenames + sizes)
    inv_hash = hashlib.sha256()
    for f, rel in zip(files, rel_paths):
        inv_hash.update(f"{rel}\t{f.stat().st_size}\n".encode("utf-8"))
    inventory_sha256 = inv_hash.hexdigest()

    # Locate key documentation and metadata files
    readme_files = [f for f in files if f.name.lower() in _DOC_FILENAMES]
    license_files = [
        f for f in files if f.name.lower() in {"license", "license.md", "license.txt", "copying", "copying.txt"}
    ]
    manifest_files = [f for f in files if f.name.lower() in _MANIFEST_FILENAMES]
    code_files = [f for f in files if f.suffix.lower() in _CODE_EXTS]
    version_files = [
        f for f in files if f.name.lower() in {"version", "version.txt", "changelog.md", "changelog", "changes.md"}
    ]

    metadata_json: dict[str, dict[str, Any]] = {}
    for f in files:
        if f.name.lower() in {
            "datapackage.json",
            "ro-crate-metadata.json",
            "codemeta.json",
            "dataset_description.json",
            "manifest.json",
        }:
            parsed = _load_json_safe(f)
            if parsed is not None:
                metadata_json[f.relative_to(root).as_posix()] = parsed

    # Aggregate searchable text corpus from README, CITATION.cff, metadata JSON, LICENSE, CHANGELOG
    text_sources: dict[str, str] = {}
    for f in files:
        lname = f.name.lower()
        if (
            lname in _DOC_FILENAMES
            or lname in {"citation.cff", "license", "license.md", "license.txt", "changelog.md", "version"}
            or f.relative_to(root).as_posix() in metadata_json
        ):
            text_sources[f.relative_to(root).as_posix()] = _read_text_safe(f)

    combined_text = "\n\n".join(text_sources.values())

    def find_match(pattern: re.Pattern[str]) -> str | None:
        for rel, txt in text_sources.items():
            m = pattern.search(txt)
            if m:
                snippet = m.group(0).strip().replace("\n", " ")[:60]
                return f"{rel} ({snippet})"
        return None

    # Data file classification for A5, R4, R5
    data_files: list[tuple[Path, str]] = []
    proprietary_files: list[str] = []
    generic_filenames: list[str] = []
    opaque_archives: list[str] = []

    for f, rel in zip(files, rel_paths):
        ext = f.suffix.lower()
        lname = f.name.lower()
        if ext in _PROPRIETARY_DATA_EXTS:
            proprietary_files.append(rel)
        if ext in _OPAQUE_ARCHIVE_EXTS and not lname.endswith((".nii.gz", ".fastq.gz", ".fq.gz", ".vcf.gz", ".tsv.gz", ".csv.gz", ".jsonl.gz")):
            opaque_archives.append(rel)
        if lname not in _DOC_FILENAMES and lname not in {"license", "license.md", "license.txt", "citation.cff", "version", "changelog.md", ".gitignore"}:
            data_files.append((f, rel))
            if _GENERIC_NAME_RE.match(f.stem):
                generic_filenames.append(rel)

    # Evaluate each of the 25 canonical signals
    results: list[SignalAudit] = []

    def add(spec: SignalSpec, state: str, evidence: str | None = None) -> None:
        pts = POINTS_PER_SIGNAL if state == "present" else 0
        results.append(
            SignalAudit(
                signal_id=spec.signal_id,
                bucket=spec.bucket,
                name=spec.name,
                state=state,
                points=pts,
                evidence=evidence,
                remediation=None if state == "present" else spec.remediation,
            )
        )

    spec_map = {s.signal_id: s for s in SIGNAL_SPECS}

    # S1: Geographic context
    ev = find_match(_GEO_RE)
    add(spec_map["S1"], "present" if ev else "source_missing", ev)

    # S2: Temporal context
    ev = find_match(_TEMPORAL_RE)
    add(spec_map["S2"], "present" if ev else "source_missing", ev)

    # S3: Contributor roles
    ev = find_match(_ROLES_RE)
    add(spec_map["S3"], "present" if ev else "source_missing", ev)

    # S4: Subject classification / keywords
    ev = None
    for rel, meta in metadata_json.items():
        if meta.get("keywords") or meta.get("subjects"):
            ev = f"{rel} (keywords/subjects)"
            break
    if not ev:
        ev = find_match(_KEYWORDS_RE)
    add(spec_map["S4"], "present" if ev else "source_missing", ev)

    # S5: Ethical transparency
    ev = find_match(_ETHICS_RE)
    add(spec_map["S5"], "present" if ev else "source_missing", ev)

    # H1: Methods documentation
    ev = find_match(_METHODS_RE)
    add(spec_map["H1"], "present" if ev else "source_missing", ev)

    # H2: Contributor ORCID
    ev = find_match(_ORCID_RE)
    add(spec_map["H2"], "present" if ev else "source_missing", ev)

    # H3: Organization ROR
    ev = find_match(_ROR_RE)
    add(spec_map["H3"], "present" if ev else "source_missing", ev)

    # H4: References (DOIs in docs/metadata)
    dois = _DOI_RE.findall(combined_text)
    if dois:
        ev = f"{len(set(dois))} unique DOI(s), e.g. {dois[0]}"
        add(spec_map["H4"], "present", ev)
    else:
        add(spec_map["H4"], "source_missing", None)

    # H5: Description quality (>= 150 words across documentation files)
    doc_words = sum(len(_read_text_safe(f).split()) for f in readme_files)
    if doc_words >= 150:
        add(spec_map["H5"], "present", f"{doc_words} words across {len(readme_files)} doc file(s)")
    elif readme_files:
        add(spec_map["H5"], "absent", f"Only {doc_words} words in documentation (< 150 words)")
    else:
        add(spec_map["H5"], "source_missing", None)

    # A1: Access status (repository-level unless explicitly declared in metadata)
    access_ev = None
    for rel, meta in metadata_json.items():
        if meta.get("access") or meta.get("accessStatus") or meta.get("isAccessibleForFree") is True:
            access_ev = f"{rel} (access declared)"
            break
    add(spec_map["A1"], "present" if access_ev else "not_evaluable", access_ev)

    # A2: License clarity
    lic_ev = None
    if license_files:
        lic_ev = license_files[0].relative_to(root).as_posix()
    else:
        for rel, meta in metadata_json.items():
            if meta.get("license") or meta.get("licenses"):
                lic_ev = f"{rel} (license field)"
                break
        if not lic_ev:
            for rel, txt in text_sources.items():
                if rel.lower().endswith("citation.cff") and re.search(r"^\s*license\s*:", txt, re.MULTILINE):
                    lic_ev = f"{rel} (license)"
                    break
    add(spec_map["A2"], "present" if lic_ev else "absent", lic_ev)

    # A3: License permissiveness (inspect LICENSE and metadata files first, then README)
    license_corpus = {
        rel: txt
        for rel, txt in text_sources.items()
        if Path(rel).name.lower() in {"license", "license.md", "license.txt", "copying", "copying.txt", "citation.cff"}
        or rel in metadata_json
    } or text_sources

    def find_in_license(pattern: re.Pattern[str]) -> str | None:
        for rel, txt in license_corpus.items():
            m = pattern.search(txt)
            if m:
                return f"{rel} ({m.group(0).strip()[:60]})"
        return None

    perm_ev = find_in_license(_PERMISSIVE_LICENSE_RE) or find_match(_PERMISSIVE_LICENSE_RE)
    restr_ev = find_in_license(_RESTRICTIVE_LICENSE_RE)
    if perm_ev and not restr_ev:
        add(spec_map["A3"], "present", perm_ev)
    elif restr_ev:
        add(spec_map["A3"], "absent", f"Restrictive license detected in {restr_ev}")
    elif lic_ev:
        add(spec_map["A3"], "absent", "License present but no recognized permissive SPDX identifier found")
    else:
        add(spec_map["A3"], "source_missing", None)

    # A4: No embargo (repository-level at deposit time)
    add(spec_map["A4"], "not_evaluable", None)

    # A5: Format openness
    if not data_files:
        add(spec_map["A5"], "source_missing", "No dataset files found in directory")
    elif proprietary_files:
        add(spec_map["A5"], "absent", f"{len(proprietary_files)} proprietary file(s): {', '.join(proprietary_files[:3])}")
    else:
        open_found = [rel for f, rel in data_files if f.suffix.lower() in _OPEN_DATA_EXTS]
        if open_found:
            add(spec_map["A5"], "present", f"All {len(data_files)} files use open formats")
        else:
            add(spec_map["A5"], "absent", "No recognized open scientific file extensions found")

    # R1: Documentation artifact
    if readme_files:
        add(spec_map["R1"], "present", ", ".join(f.relative_to(root).as_posix() for f in readme_files[:3]))
    else:
        add(spec_map["R1"], "absent", None)

    # R2: Analysis code
    if code_files:
        add(spec_map["R2"], "present", f"{len(code_files)} script/notebook file(s), e.g. {code_files[0].relative_to(root).as_posix()}")
    else:
        add(spec_map["R2"], "absent", None)

    # R3: Package manifest / checksums
    if manifest_files:
        add(spec_map["R3"], "present", manifest_files[0].relative_to(root).as_posix())
    else:
        add(spec_map["R3"], "absent", None)

    # R4: Transparent packaging
    if not files:
        add(spec_map["R4"], "source_missing", None)
    elif opaque_archives and not manifest_files:
        add(spec_map["R4"], "absent", f"Unindexed archive(s): {', '.join(opaque_archives[:3])}")
    else:
        add(spec_map["R4"], "present", "Files are directly inspectable (no opaque unindexed archives)")

    # R5: Meaningful filenames
    if not data_files:
        add(spec_map["R5"], "source_missing", None)
    elif generic_filenames:
        add(spec_map["R5"], "absent", f"Generic filename(s): {', '.join(generic_filenames[:4])}")
    else:
        add(spec_map["R5"], "present", f"All {len(data_files)} data/code filenames are descriptive")

    # E1: Related publication
    pub_ev = None
    for rel, txt in text_sources.items():
        if re.search(r"(?:preferred-citation|publication|paper|manuscript|preprint|biorxiv|medrxiv|arxiv)", txt, re.IGNORECASE) and _DOI_RE.search(txt):
            pub_ev = f"{rel} ({_DOI_RE.search(txt).group(0)})"
            break
    add(spec_map["E1"], "present" if pub_ev else "source_missing", pub_ev)

    # E2: Related data or software
    ev = find_match(_REPO_URL_RE)
    add(spec_map["E2"], "present" if ev else "source_missing", ev)

    # E3: Funding metadata
    ev = find_match(_GRANT_RE)
    add(spec_map["E3"], "present" if ev else "source_missing", ev)

    # E4: Version tracking
    ver_ev = None
    if version_files:
        ver_ev = version_files[0].relative_to(root).as_posix()
    else:
        for rel, meta in metadata_json.items():
            if meta.get("version"):
                ver_ev = f"{rel} (version={meta['version']})"
                break
        if not ver_ev:
            for rel, txt in text_sources.items():
                if rel.lower().endswith("citation.cff") and re.search(r"^\s*version\s*:", txt, re.MULTILINE):
                    ver_ev = f"{rel} (version)"
                    break
    add(spec_map["E4"], "present" if ver_ev else "absent", ver_ev)

    # E5: Community standards
    ev = find_match(_STANDARD_RE)
    add(spec_map["E5"], "present" if ev else "source_missing", ev)

    bucket_scores = {b: 0 for b in ("S", "H", "A", "R", "E")}
    for s in results:
        bucket_scores[s.bucket] += s.points

    share_score = sum(bucket_scores.values())
    local_ceiling = sum(POINTS_PER_SIGNAL for spec in SIGNAL_SPECS if spec.local_evaluable)

    return AuditReport(
        target_path=str(root),
        rubric_version=AUDIT_RUBRIC_VERSION,
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        file_count=len(files),
        total_bytes=total_bytes,
        share_score=share_score,
        local_evaluable_ceiling=local_ceiling,
        bucket_scores=bucket_scores,
        signals=results,
        inventory_sha256=inventory_sha256,
        proprietary_files=proprietary_files,
        generic_filenames=generic_filenames,
        opaque_archives=opaque_archives,
    )


def init_metadata_scaffold(directory: str | Path, *, force: bool = False) -> list[str]:
    """Generate a Frictionless datapackage.json with SHA-256 checksums and starter CITATION.cff."""
    root = Path(directory).resolve()
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Target directory does not exist: {root}")

    created: list[str] = []
    dp_path = root / "datapackage.json"
    if force or not dp_path.exists():
        resources = []
        for f in _iter_files(root):
            if f.name == "datapackage.json":
                continue
            rel = f.relative_to(root).as_posix()
            resources.append(
                {
                    "name": re.sub(r"[^a-z0-9._-]+", "-", f.stem.lower()).strip("-") or "resource",
                    "path": rel,
                    "format": f.suffix.lstrip(".").lower() or "bin",
                    "bytes": f.stat().st_size,
                    "hash": f"sha256:{_sha256_file(f)}",
                }
            )
        payload = {
            "profile": "data-package",
            "name": re.sub(r"[^a-z0-9._-]+", "-", root.name.lower()).strip("-") or "dataset",
            "title": root.name,
            "version": "0.1.0",
            "description": "TODO: Describe what this dataset measures, how it was collected, and key variables.",
            "keywords": ["open-science", "research-data"],
            "licenses": [
                {
                    "name": "CC-BY-4.0",
                    "path": "https://creativecommons.org/licenses/by/4.0/",
                    "title": "Creative Commons Attribution 4.0 International",
                }
            ],
            "resources": resources,
        }
        dp_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        created.append("datapackage.json")

    cff_path = root / "CITATION.cff"
    if force or not cff_path.exists():
        cff = (
            "cff-version: 1.2.0\n"
            'message: "If you use this dataset, please cite it as below."\n'
            f'title: "{root.name}"\n'
            "type: dataset\n"
            "version: 0.1.0\n"
            f"date-released: {datetime.now(timezone.utc).strftime('%Y-%m-%d')}\n"
            "license: CC-BY-4.0\n"
            "keywords:\n"
            "  - open-science\n"
            "  - research-data\n"
            "authors:\n"
            '  - given-names: "TODO"\n'
            '    family-names: "Author"\n'
            '    orcid: "https://orcid.org/0000-0000-0000-0000"\n'
        )
        cff_path.write_text(cff, encoding="utf-8")
        created.append("CITATION.cff")

    return created


def _badge_color(score: int) -> str:
    if score >= 80:
        return "059669"
    if score >= 60:
        return "1E42A8"
    if score >= 40:
        return "D97706"
    return "B91C1C"


def render_terminal_report(report: AuditReport) -> str:
    """Render a crisp, dependency-free plain-text terminal audit summary."""
    lines = [
        f"SHARE Pre-Deposit Audit  |  Score: {report.share_score}/100 (local ceiling: {report.local_evaluable_ceiling}/100)",
        f"Target: {report.target_path}  ({report.file_count} files, {report.total_bytes:,} bytes)",
        f"Buckets: S={report.bucket_scores['S']}/20  H={report.bucket_scores['H']}/20  A={report.bucket_scores['A']}/20  R={report.bucket_scores['R']}/20  E={report.bucket_scores['E']}/20",
        f"Inventory SHA-256: {report.inventory_sha256[:16]}...",
        "",
        "Signal Audit (25 signals x 4 points, fixed denominator):",
    ]
    state_tag = {
        "present": "[PASS +4]",
        "absent": "[FAIL  0]",
        "source_missing": "[MISS  0]",
        "not_evaluable": "[REPO  0]",
    }
    for s in report.signals:
        ev = f" -- {s.evidence}" if s.evidence else ""
        lines.append(f"  {s.signal_id} {state_tag[s.state]} {s.name}{ev}")

    fixes = [s for s in report.signals if s.state in {"absent", "source_missing"} and s.remediation]
    if fixes:
        lines.append("")
        lines.append(f"Top Actionable Fixes (+{len(fixes) * POINTS_PER_SIGNAL} points available locally):")
        for s in fixes[:8]:
            lines.append(f"  +4 pts ({s.signal_id} {s.name}): {s.remediation}")

    return "\n".join(lines)


def render_markdown_report(report: AuditReport) -> str:
    """Render a PR/README-ready Markdown SHARE pre-deposit receipt with badge."""
    color = _badge_color(report.share_score)
    badge = (
        f"![SHARE Pre-Deposit Score](https://img.shields.io/badge/"
        f"SHARE%20Pre--Deposit-{report.share_score}%2F100-{color}?labelColor=0F172A)"
    )
    lines = [
        "# SHARE Pre-Deposit Readiness Report",
        "",
        badge,
        "",
        f"- **Local SHARE Score:** `{report.share_score} / 100` (local evaluable ceiling: `{report.local_evaluable_ceiling} / 100`; `A1` and `A4` are assigned by the repository at deposit time)",
        f"- **Files Audited:** `{report.file_count}` (`{report.total_bytes:,}` bytes)",
        f"- **Inventory SHA-256:** `{report.inventory_sha256}`",
        f"- **Generated At:** `{report.generated_at}`",
        f"- **Rubric:** `{report.rubric_version}` (aligned with https://github.com/ConductScience-Foundation/share-framework and https://sharescore.org)",
        "",
        "## Bucket Summary",
        "",
        "| Bucket | Score | Max |",
        "| --- | ---: | ---: |",
        f"| **S** — Stewardship | {report.bucket_scores['S']} | 20 |",
        f"| **H** — Harmonization | {report.bucket_scores['H']} | 20 |",
        f"| **A** — Access | {report.bucket_scores['A']} | 20 |",
        f"| **R** — Reusability | {report.bucket_scores['R']} | 20 |",
        f"| **E** — Engagement | {report.bucket_scores['E']} | 20 |",
        f"| **Total** | **{report.share_score}** | **100** |",
        "",
        "## Signal Breakdown",
        "",
        "| Signal | Name | State | Points | Evidence / Remediation |",
        "| --- | --- | --- | ---: | --- |",
    ]
    for s in report.signals:
        detail = s.evidence if s.evidence else (s.remediation or "")
        detail = detail.replace("|", "\\|")
        lines.append(f"| `{s.signal_id}` | {s.name} | `{s.state}` | {s.points} | {detail} |")

    lines.extend(
        [
            "",
            "## README Badge Snippet",
            "",
            "```markdown",
            f"[{badge}](https://sharescore.org)",
            "```",
        ]
    )
    return "\n".join(lines) + "\n"
