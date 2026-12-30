#!/usr/bin/env python3
"""
Generate publications.md from publications.bib using APA-style formatting.

Usage:
    python generate_publications.py

This script reads publications.bib and generates a formatted markdown file
with publications organized by category and numbered in reverse order.
"""

import bibtexparser
from bibtexparser.bparser import BibTexParser
from bibtexparser.customization import convert_to_unicode
from collections import defaultdict
import re


# Clinical trial metadata: NCT ID -> (name, cancer type, phase)
TRIAL_INFO = {
    '03568097': ('PAVE: Intercalated Avelumab plus platinum-based chemotherapy in patients with Extensive-Stage Small-Cell Lung Cancer', 'Lung Cancer', 'Phase II'),
    '05372081': ('SNF-CLIMEDIN: Digital support and intervention in patients with advanced NSCLC', 'Lung Cancer', 'Non-interventional'),
    '03311750': ('A-REPEAT: Anti-EGFR re-challenge with chemotherapy in RAS wild-type advanced colorectal cancer', 'Colorectal Cancer', 'Phase II'),
    '02512458': ('CabaBone: Cabazitaxel in patients with castration-resistant prostate cancer and osseous metastases', 'Prostate Cancer', 'Phase II'),
    '03745430': ('RACING: Ramucirumab combined with nab-paclitaxel and gemcitabine as first-line chemotherapy in advanced pancreatic adenocarcinoma', 'Pancreatic Cancer', 'Phase I/II'),
    '04983628': ('TR9/21 (ProProstate): Molecular profiling in prostate cancer', 'Prostate Cancer', 'Translational'),
    '05758948': ('Germline and somatic pathogenic variants in patients with de novo metastatic breast cancer', 'Breast Cancer', 'Translational'),
    '07561346': ('Clinico-pathological and genomic features of HER2-low early breast cancer', 'Breast Cancer', 'Translational'),
    '07545434': ('Prognostic role of TILs and CD8+ T cells in operable breast cancer', 'Breast Cancer', 'Translational'),
    '07521397': ('Pooled analysis of adjuvant dose-dense sequential chemotherapy in early breast cancer (seven HeCOG studies)', 'Breast Cancer', 'Observational'),
    '04365790': ('HE10/13: Dose-dense chemotherapy in triple-negative and HER2-positive early breast cancer', 'Breast Cancer', 'Translational'),
    '04403984': ('HE10A13: Genomic alterations in luminal A and luminal B early breast cancer', 'Breast Cancer', 'Translational'),
}
CANCER_ORDER = ['Lung Cancer', 'Colorectal Cancer', 'Pancreatic Cancer', 'Prostate Cancer', 'Breast Cancer']


def is_owner_initial(first):
    """True when the given names start with N (Nikolaos), or are absent.

    Other Korfiatis co-authors (e.g. Korfiatis, A.) are not the owner.
    """
    first = first.replace('{', '').replace('}', '').strip()
    return not first or first[:1].upper() == 'N'


def is_owner(author):
    """True for the owner's own name in a BibTeX author string."""
    author = author.strip()
    if ',' in author:
        last, first = [x.strip() for x in author.split(',', 1)]
    else:
        parts = author.split()
        last, first = (parts[-1], ' '.join(parts[:-1])) if parts else ('', '')
    return 'korfiatis' in last.lower() and is_owner_initial(first)


def coauthors_with(authors_str):
    """Co-authors other than the owner as 'S. Alexaki, P. Kourouthanassis and M. Argyropoulou'.

    Used for working papers, which are listed as 'Title (with ...)'.
    Returns '' for a solo paper.
    """
    names = []
    for author in [a.strip() for a in authors_str.replace('\n', ' ').split(' and ') if a.strip()]:
        if is_owner(author):
            continue
        author = author.replace('{', '').replace('}', '')
        if ',' in author:
            last, first = [x.strip() for x in author.split(',', 1)]
        else:
            parts = author.split()
            last, first = parts[-1], ' '.join(parts[:-1])
        initials = ' '.join(n[0].upper() + '.' for n in first.replace('.', ' ').split() if n)
        names.append(f"{initials} {last}".strip())
    if len(names) > 1:
        return ', '.join(names[:-1]) + ' and ' + names[-1]
    return names[0] if names else ''


def format_authors_apa(authors_str, highlight_author="Korfiatis"):
    """Format authors in APA style: Last, F.I., Last, F.I., & Last, F.I.

    Underlines the specified author name for highlighting.
    """
    if not authors_str:
        return ""

    # Split by ' and ' to get individual authors
    authors = [a.strip() for a in authors_str.replace('\n', ' ').split(' and ')]
    formatted = []

    for author in authors:
        # Handle "Last, First" format
        if ',' in author:
            parts = author.split(',', 1)
            last = parts[0].strip()
            first = parts[1].strip() if len(parts) > 1 else ""
        else:
            # Handle "First Last" format
            parts = author.strip().split()
            if len(parts) >= 2:
                last = parts[-1]
                first = ' '.join(parts[:-1])
            else:
                last = author
                first = ""

        # Get initials
        if first:
            initials = '.'.join([n[0].upper() for n in first.split() if n]) + '.'
            author_formatted = f"{last}, {initials}"
        else:
            author_formatted = last

        # Highlight the specified author with underline
        if highlight_author and highlight_author.lower() in last.lower() and is_owner_initial(first):
            author_formatted = f"<ins>{author_formatted}</ins>"

        formatted.append(author_formatted)

    # APA style: use & before last author
    if len(formatted) > 1:
        return ', '.join(formatted[:-1]) + ', & ' + formatted[-1]
    return formatted[0] if formatted else ""


def format_entry_apa(entry):
    """Format a single BibTeX entry in APA style."""
    entry_type = entry.get('ENTRYTYPE', 'article').lower()

    authors = format_authors_apa(entry.get('author', ''))
    year = entry.get('year', '')
    title = entry.get('title', '').replace('{', '').replace('}', '').replace('---', '—').replace('--', '–')

    # Get optional fields
    journal = entry.get('journal', '')
    booktitle = entry.get('booktitle', '')
    volume = entry.get('volume', '')
    number = entry.get('number', '')
    pages = entry.get('pages', '').replace('--', '–')  # Convert LaTeX dash to en-dash
    publisher = entry.get('publisher', '')
    address = entry.get('address', '')
    doi = entry.get('doi', '')
    url = entry.get('url', '')
    note = entry.get('note', '')
    school = entry.get('school', '')
    institution = entry.get('institution', '')
    editor = entry.get('editor', '')
    cabs = entry.get('cabs', '')  # Custom field for CABS ranking
    nct = entry.get('nct', '')  # Custom field for clinical trial ID

    if entry.get('category', '') == 'workingpaper':
        # Working papers: title first, co-authors in a parenthesis, no year
        others = coauthors_with(entry.get('author', ''))
        result = f"{title} (with {others})." if others else f"{title}."
    else:
        result = f"{authors} ({year}). {title}."

    if entry_type == 'article':
        if journal:
            result += f" *{journal}*"
            if volume:
                result += f", Vol. {volume}"
                if number:
                    result += f", No. {number}"
            if pages:
                result += f", pp. {pages}"
            result += "."
            if note:
                result += f" {note}."

    elif entry_type == 'inproceedings' or entry_type == 'conference':
        if booktitle:
            result += f" *{booktitle}*"
            if pages:
                result += f", {pages}"
            result += "."
        if address:
            result += f" {address}."

    elif entry_type == 'incollection' or entry_type == 'inbook':
        if editor:
            ed_formatted = format_authors_apa(editor)
            result += f" In {ed_formatted} (Ed" + ("s" if ' and ' in editor else "") + f".), *{booktitle}*"
        elif booktitle:
            result += f" In *{booktitle}*"
        if pages:
            result += f", {pages}"
        result += "."
        if publisher:
            result += f" {publisher}."
        if note:
            result += f" {note}."

    elif entry_type == 'phdthesis' or entry_type == 'mastersthesis':
        if address:
            result += f" {address}:"
        if school:
            result += f" *{school}*"
            if pages:
                result += f", {pages} p."
            else:
                result += "."
        if note:
            result += f" ({note})"

    elif entry_type == 'techreport':
        if institution:
            result += f" *{institution}*."
        if number:
            result += f" ({number})."

    elif entry_type == 'misc':
        if journal:
            result += f" *{journal}*"
            if volume:
                result += f", {volume}"
            if pages:
                result += f", {pages}"
            result += "."
        if note:
            result += f" {note}"

    # Add CABS ranking if present
    if cabs:
        result += f" **(CABS {cabs})**"

    # Add NCT identifier if present
    if nct:
        result += f" **(NCT{nct})**"

    # Add URL links if present
    urls = []
    if doi:
        urls.append(f"[DOI](https://doi.org/{doi})")
    if url:
        urls.append(f"[{entry.get('urlname', 'Link')}]({url})")
    url2 = entry.get('url2', '')
    if url2:
        urls.append(f"[{entry.get('urlname2', 'Link')}]({url2})")
    url3 = entry.get('url3', '')
    if url3:
        urls.append(f"[{entry.get('urlname3', 'Link')}]({url3})")
    if urls:
        result += " " + " | ".join(urls)

    return result


def load_bibtex(filename):
    """Load and parse BibTeX file."""
    parser = BibTexParser(common_strings=True)
    parser.customization = convert_to_unicode

    with open(filename, 'r', encoding='utf-8') as f:
        bib_database = bibtexparser.load(f, parser=parser)

    return bib_database.entries


# Section order and titles of the full list (publications.md). The site
# nkorf.github.io imports numbered_by_category() so both number alike.
CATEGORY_ORDER = [
    ('workingpaper', 'Working Papers and Papers under Review'),
    ('software', 'Released Software'),
    ('dataset', 'Datasets and Benchmarks'),
    ('dissertation', 'Dissertations'),
    ('journal', 'Journal Articles'),
    ('conference', 'Conference Proceedings'),
    ('book', 'Contributions in Books and Edited Volumes'),
    ('deliverable', 'Deliverables and Project Related Publications'),
]


def section_sort_key(entry):
    """Newest year first; within a year, papers under preparation after the rest.

    sorted() is stable, so entries with equal keys keep their .bib order.
    """
    venue = entry.get('journal', '').replace('{', '').replace('}', '').strip().lower()
    return (-int(entry.get('year', '0')), 1 if venue == 'under preparation' else 0)


def numbered_by_category(entries):
    """Group entries into the CATEGORY_ORDER sections, newest first.

    Returns a list of (category_key, category_title, [(number, entry), ...]).
    Numbers run in reverse, so the newest entry of a section carries the
    highest number. Within a year, entries keep their publications.bib order.
    Categories outside CATEGORY_ORDER are left out.
    """
    categories = defaultdict(list)
    for entry in entries:
        categories[entry.get('category', 'other').lower()].append(entry)

    groups = []
    for cat_key, cat_title in CATEGORY_ORDER:
        cat_entries = sorted(categories.get(cat_key, []), key=section_sort_key)
        if not cat_entries:
            continue
        total = len(cat_entries)
        groups.append((cat_key, cat_title,
                       [(total - i, entry) for i, entry in enumerate(cat_entries)]))
    return groups


def generate_markdown(entries, output_file='publications.md'):
    """Generate markdown file from BibTeX entries."""

    lines = [
        "[[Working Papers]](working_papers.md)  [[CABS Ranked]](ref.md)  [[By Year]](by_year.md)  [[Clinical Trials]](clinical_trials.md)  [[Policy Impact]](policy_citations.md)",
        "",
        "# Full List of Publications (Chronological Order)",
        "",
        "_Note: CABS denotes classification ranked according to the Chartered Association of Business Schools (CABS) Academic Journal Guide_",
        "",
    ]

    for cat_key, cat_title, numbered in numbered_by_category(entries):
        if cat_key == 'workingpaper':
            # Listed on their own page, working_papers.md
            continue
        lines.append("---")
        lines.append("")
        lines.append(f"## {cat_title}")
        lines.append("")

        for num, entry in numbered:
            formatted = format_entry_apa(entry)
            lines.append(f"**[{num}]** {formatted}")
            lines.append("")

    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))

    print(f"Generated {output_file} with {len(entries)} entries")


def generate_working_papers(entries, output_file='working_papers.md'):
    """Generate the working papers page: papers under review first, then those
    under preparation. Numbers come from numbered_by_category(), so they match
    the site nkorf.github.io."""

    lines = [
        "[[Publications List]](publications.md)  [[CABS Ranked]](ref.md)  [[By Year]](by_year.md)  [[Clinical Trials]](clinical_trials.md)  [[Policy Impact]](policy_citations.md)",
        "",
        "# Working Papers and Papers under Review",
        "",
    ]

    # One subsection per status word in the `journal` field, in this order.
    # Numbers stay continuous across subsections.
    subsections = [('under review', 'Under Review'), ('under preparation', 'Under Preparation')]
    numbered = []
    for cat_key, _, group in numbered_by_category(entries):
        if cat_key == 'workingpaper':
            numbered = group

    def status_of(entry):
        return entry.get('journal', '').replace('{', '').replace('}', '').strip().lower()

    known = {key for key, _ in subsections}
    other = [(n, e) for n, e in numbered if status_of(e) not in known]
    if other:
        print(f"WARNING: working papers with an unknown status left out: {[e.get('ID') for _, e in other]}")

    count = 0
    for status, heading in subsections:
        group = [(n, e) for n, e in numbered if status_of(e) == status]
        if not group:
            continue
        lines.append("---")
        lines.append("")
        lines.append(f"## {heading}")
        lines.append("")
        for num, entry in group:
            lines.append(f"**[{num}]** {format_entry_apa(entry)}")
            lines.append("")
            count += 1

    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))

    print(f"Generated {output_file} with {count} working papers")


def generate_clinical_trials(entries, output_file='clinical_trials.md'):
    """Generate clinical trials markdown file from BibTeX entries."""

    trial_info = TRIAL_INFO

    # Group entries by NCT ID
    trials = defaultdict(list)
    for entry in entries:
        nct = entry.get('nct', '')
        if nct:
            trials[nct].append(entry)

    # Sort publications within each trial by year (descending)
    for nct in trials:
        trials[nct].sort(key=lambda x: int(x.get('year', '0')), reverse=True)

    # Group trials by cancer type
    cancer_types = defaultdict(list)
    for nct, pubs in trials.items():
        if nct in trial_info:
            cancer_type = trial_info[nct][1]
            cancer_types[cancer_type].append((nct, pubs))

    # Order cancer types
    cancer_order = CANCER_ORDER

    lines = [
        "[[Working Papers]](working_papers.md)  [[Publications List]](publications.md)  [[CABS Ranked]](ref.md)  [[By Year]](by_year.md)  [[Policy Impact]](policy_citations.md)",
        "",
        "# Clinical Trials",
        "",
        "_The following is a list of Clinical trials by therapeutic areas which I have coordinated as Senior Statistician at the Hellenic Cooperative Oncology Group (HeCOG). Clinicaltrials.gov identifier in brackets_",
        "",
    ]

    trial_num = len(trials)
    for cancer_type in cancer_order:
        if cancer_type not in cancer_types:
            continue

        lines.append("---")
        lines.append("")
        lines.append(f"## {cancer_type}")
        lines.append("")

        for nct, pubs in cancer_types[cancer_type]:
            trial_data = trial_info.get(nct, ('Unknown Trial', '', ''))
            trial_name = trial_data[0]
            trial_phase = trial_data[2] if len(trial_data) > 2 else ''
            phase_str = f" [{trial_phase}]" if trial_phase else ""
            lines.append(f"**[{trial_num}]** ClinicalTrials.gov Identifier: **[NCT{nct}](https://clinicaltrials.gov/study/NCT{nct})** - {trial_name}{phase_str}")
            lines.append("")

            # List all publications for this trial
            for entry in pubs:
                formatted = format_entry_apa(entry)
                # Remove the NCT identifier from the formatted string since it's already in the header
                formatted = formatted.replace(f" **(NCT{nct})**", "")
                lines.append(f"   * {formatted}")
                lines.append("")

            trial_num -= 1

    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))

    print(f"Generated {output_file} with {len(trials)} clinical trials")


def generate_cabs_ranked(entries, output_file='ref.md'):
    """Generate CABS ranked publications markdown file from BibTeX entries."""

    # Filter entries with CABS ranking
    cabs_entries = [e for e in entries if e.get('cabs', '')]

    # Group by CABS ranking
    cabs_groups = defaultdict(list)
    for entry in cabs_entries:
        cabs_rank = entry.get('cabs', '')
        cabs_groups[cabs_rank].append(entry)

    # Sort each group by year (descending)
    for rank in cabs_groups:
        cabs_groups[rank].sort(key=lambda x: int(x.get('year', '0')), reverse=True)

    # CABS rankings in order (highest first)
    cabs_order = ['4', '3', '2', '1']

    lines = [
        "[[Working Papers]](working_papers.md)  [[Publications List]](publications.md)  [[By Year]](by_year.md)  [[Clinical Trials]](clinical_trials.md)  [[Policy Impact]](policy_citations.md)",
        "",
        "# CABS Ranked Publications",
        "",
        "_Publications ranked according to the Chartered Association of Business Schools (CABS) Academic Journal Guide_",
        "",
    ]

    for rank in cabs_order:
        if rank not in cabs_groups:
            continue

        lines.append("---")
        lines.append("")
        lines.append(f"## CABS {rank}")
        lines.append("")

        rank_entries = cabs_groups[rank]
        total = len(rank_entries)

        for i, entry in enumerate(rank_entries):
            num = total - i
            formatted = format_entry_apa(entry)
            # Remove the CABS indicator since it's already in the section header
            formatted = formatted.replace(f" **(CABS {rank})**", "")
            lines.append(f"**[{num}]** {formatted}")
            lines.append("")

    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))

    print(f"Generated {output_file} with {len(cabs_entries)} CABS ranked publications")


def generate_by_year(entries, output_file='by_year.md'):
    """Generate publications grouped by year markdown file from BibTeX entries."""

    # Group entries by year
    year_groups = defaultdict(list)
    for entry in entries:
        year = entry.get('year', 'Unknown')
        year_groups[year].append(entry)

    # Sort years descending
    sorted_years = sorted(year_groups.keys(), key=lambda x: int(x) if x.isdigit() else 0, reverse=True)

    lines = [
        "[[Working Papers]](working_papers.md)  [[Publications List]](publications.md)  [[CABS Ranked]](ref.md)  [[Clinical Trials]](clinical_trials.md)  [[Policy Impact]](policy_citations.md)",
        "",
        "# Publications by Year",
        "",
        "_All publications grouped by year of publication_",
        "",
    ]

    for year in sorted_years:
        lines.append("---")
        lines.append("")
        lines.append(f"## {year}")
        lines.append("")

        year_entries = year_groups[year]
        total = len(year_entries)
        for i, entry in enumerate(year_entries):
            num = total - i
            formatted = format_entry_apa(entry)
            lines.append(f"**[{num}]** {formatted}")
            lines.append("")

    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))

    print(f"Generated {output_file} with publications across {len(sorted_years)} years")


PATENT_OFFICES = {'US': 'USPTO', 'WO': 'WIPO', 'EP': 'EPO', 'CN': 'CNIPA', 'JP': 'JPO', 'KR': 'KIPO'}


def patent_office(patent_id):
    """Issuing office of a patent number, from its two-letter prefix."""
    return PATENT_OFFICES.get(patent_id[:2].upper(), 'patent')


def generate_policy_citations(entries, output_file='policy_citations.md'):
    """Generate policy and patent citations markdown file from BibTeX entries."""

    # Filter entries with policy citations or patent citations
    impact_entries = [e for e in entries if e.get('policycitation', '') or e.get('patentcitation', '')]

    # Sort by publication year (most recent first)
    def get_publication_year(entry):
        try:
            return int(entry.get('year', '0'))
        except ValueError:
            return 0

    impact_entries.sort(key=get_publication_year, reverse=True)

    # Count total citations
    total_policy = 0
    total_patents = 0
    for entry in impact_entries:
        citations_str = entry.get('policycitation', '')
        if citations_str:
            total_policy += len(citations_str.split(';;'))
        patent_str = entry.get('patentcitation', '')
        if patent_str:
            total_patents += len(patent_str.split(';;'))

    lines = [
        "[[Working Papers]](working_papers.md)  [[Publications List]](publications.md)  [[CABS Ranked]](ref.md)  [[By Year]](by_year.md)  [[Clinical Trials]](clinical_trials.md)",
        "",
        "# Policy Impact",
        "",
        "_Research cited in policy documents, governmental/intergovernmental publications, and patents_",
        "",
        "---",
        "",
    ]

    def format_coauthors(authors_str):
        """Format co-authors, excluding Korfiatis."""
        if not authors_str:
            return ""
        authors = [a.strip() for a in authors_str.replace('\n', ' ').split(' and ')]
        coauthors = []
        for author in authors:
            if not is_owner(author):
                # Handle "Last, First" format
                if ',' in author:
                    parts = author.split(',', 1)
                    last = parts[0].strip().replace('{', '').replace('}', '').replace("'", '').replace('\\', '')
                    first = parts[1].strip() if len(parts) > 1 else ""
                else:
                    parts = author.strip().split()
                    if len(parts) >= 2:
                        last = parts[-1]
                        first = ' '.join(parts[:-1])
                    else:
                        last = author
                        first = ""
                # Get initials
                if first:
                    initials = '.'.join([n[0].upper() for n in first.split() if n]) + '.'
                    coauthors.append(f"{last}, {initials}")
                else:
                    coauthors.append(last)
        if not coauthors:
            return ""
        if len(coauthors) == 1:
            return coauthors[0]
        return ', '.join(coauthors[:-1]) + ' and ' + coauthors[-1]

    total = len(impact_entries)
    for i, entry in enumerate(impact_entries):
        num = total - i
        # Get publication details
        title = entry.get('title', '').replace('{', '').replace('}', '')
        journal = (entry.get('journal', '') or entry.get('booktitle', '')).replace('{', '').replace('}', '')
        year = entry.get('year', '')
        cabs = entry.get('cabs', '')
        doi = entry.get('doi', '')
        authors = entry.get('author', '')

        cabs_str = f" (CABS {cabs})" if cabs else ""
        doi_link = f" [DOI](https://doi.org/{doi})" if doi else ""
        coauthors = format_coauthors(authors)
        coauthor_str = f", co-authored with {coauthors}" if coauthors else ""

        # Parse all policy citations (multiple separated by ;;)
        citations_str = entry.get('policycitation', '')
        if citations_str:
            citations = citations_str.split(';;')
            for citation in citations:
                parts = citation.split('|')
                if len(parts) >= 3:
                    cite_title = parts[0].strip()
                    cite_source = parts[1].strip()
                    cite_year = parts[2].strip()
                else:
                    cite_title = citation.strip()
                    cite_source = ""
                    cite_year = ""
                lines.append(f"**[{num}]** The {year} paper «{title}»{coauthor_str}, published in *{journal}*{cabs_str}, has been cited in the document «{cite_title}» ({cite_year}) by *{cite_source}*.{doi_link}")
                lines.append("")

        # Parse all patent citations (format: title|company|patent_id|year)
        patent_str = entry.get('patentcitation', '')
        if patent_str:
            patents = []
            for patent in patent_str.split(';;'):
                parts = [p.strip() for p in patent.split('|')]
                if len(parts) >= 4:
                    patents.append(tuple(parts[:4]))
                else:
                    patents.append((patent.strip(), "", "", ""))
            if len(patents) == 1:
                patent_title, patent_company, patent_id, patent_year = patents[0]
                lines.append(f"**[{num}]** The {year} paper «{title}»{coauthor_str}, published in *{journal}*{cabs_str}, has been cited as Prior Art in the *{patent_company}* patent titled «{patent_title}», {patent_office(patent_id)} [{patent_id}](https://patents.google.com/patent/{patent_id}) ({patent_year}).{doi_link}")
            else:
                # Several patents for one paper: the paper once, then one line per patent by grant year.
                patents.sort(key=lambda p: (p[3], p[2]))
                companies = sorted({p[1] for p in patents if p[1]})
                company_str = f" *{' and '.join(companies)}*" if companies else ""
                doi_paren = f" ([DOI](https://doi.org/{doi}))" if doi else ""
                lines.append(f"**[{num}]** The {year} paper «{title}»{coauthor_str}, published in *{journal}*{cabs_str}{doi_paren}, has been cited as Prior Art in {len(patents)}{company_str} patents:")
                lines.append("")
                for t, _, pid, y in patents:
                    lines.append(f"- «{t}», {patent_office(pid)} [{pid}](https://patents.google.com/patent/{pid}) ({y})")
            lines.append("")

    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))

    print(f"Generated {output_file} with {total_policy} policy citations and {total_patents} patent citations across {len(impact_entries)} publications")


def format_authors_latex(authors_str, highlight_author="Korfiatis"):
    """Format authors in APA style for LaTeX: Last, F.I., Last, F.I., \\& Last, F.I.

    Underlines the specified author name for highlighting.
    """
    if not authors_str:
        return ""

    # Split by ' and ' to get individual authors
    authors = [a.strip() for a in authors_str.replace('\n', ' ').split(' and ')]
    formatted = []

    for author in authors:
        # Handle "Last, First" format
        if ',' in author:
            parts = author.split(',', 1)
            last = parts[0].strip()
            first = parts[1].strip() if len(parts) > 1 else ""
        else:
            # Handle "First Last" format
            parts = author.strip().split()
            if len(parts) >= 2:
                last = parts[-1]
                first = ' '.join(parts[:-1])
            else:
                last = author
                first = ""

        # Get initials
        if first:
            initials = '.'.join([n[0].upper() for n in first.split() if n]) + '.'
            author_formatted = f"{last}, {initials}"
        else:
            author_formatted = last

        # Escape LaTeX special characters
        author_formatted = author_formatted.replace('&', '\\&')

        # Highlight the specified author with underline
        if highlight_author and highlight_author.lower() in last.lower() and is_owner_initial(first):
            author_formatted = f"\\underline{{{author_formatted}}}"

        formatted.append(author_formatted)

    # APA style: use \& before last author
    if len(formatted) > 1:
        return ', '.join(formatted[:-1]) + ', \\& ' + formatted[-1]
    return formatted[0] if formatted else ""


def escape_latex(text):
    """Escape LaTeX special characters in text."""
    if not text:
        return text
    # Order matters - escape backslash first
    text = text.replace('&', '\\&')
    text = text.replace('%', '\\%')
    text = text.replace('_', '\\_')
    text = text.replace('#', '\\#')
    text = text.replace('$', '\\$')
    return text


def format_entry_latex(entry):
    """Format a single BibTeX entry in APA style for LaTeX."""
    entry_type = entry.get('ENTRYTYPE', 'article').lower()

    authors = format_authors_latex(entry.get('author', ''))
    year = entry.get('year', '')
    title = entry.get('title', '').replace('{', '').replace('}', '').replace('---', '---').replace('--', '--')
    # Escape LaTeX special characters in title
    title = escape_latex(title)

    # Get optional fields
    journal = entry.get('journal', '')
    booktitle = entry.get('booktitle', '')
    volume = escape_latex(entry.get('volume', ''))
    number = escape_latex(entry.get('number', ''))
    pages = entry.get('pages', '').replace('--', '--')
    publisher = entry.get('publisher', '')
    address = entry.get('address', '')
    doi = entry.get('doi', '')
    url = entry.get('url', '')
    editor = entry.get('editor', '')
    cabs = entry.get('cabs', '')  # CABS ranking
    scimago = entry.get('scimago', '')  # Scimago quartile

    # Escape special chars in journal/booktitle
    journal = escape_latex(journal)
    booktitle = escape_latex(booktitle)

    result = f"{authors} ({year}). {title}."

    note = entry.get('note', '')
    if entry_type == 'article':
        if journal:
            result += f" \\textit{{{journal}}}"
            if volume:
                result += f", Vol. {volume}"
                if number:
                    result += f", No. {number}"
            if pages:
                result += f", pp. {pages}"
            result += "."
            if note:
                result += f" {escape_latex(note)}."

    elif entry_type == 'inproceedings' or entry_type == 'conference':
        if booktitle:
            result += f" \\textit{{{booktitle}}}"
            if pages:
                result += f", {pages}"
            result += "."
        if address:
            result += f" {address}."

    elif entry_type == 'incollection' or entry_type == 'inbook':
        if editor:
            ed_formatted = format_authors_latex(editor, highlight_author=None)
            result += f" In {ed_formatted} (Ed" + ("s" if ' and ' in editor else "") + f".), \\textit{{{booktitle}}}"
        elif booktitle:
            result += f" In \\textit{{{booktitle}}}"
        if pages:
            result += f", {pages}"
        result += "."
        if publisher:
            result += f" {publisher}."
        if note:
            result += f" {escape_latex(note)}."

    # Add CABS ranking and Scimago quartile if present
    rankings = []
    if cabs:
        rankings.append(f"CABS {cabs}")
    if scimago:
        rankings.append(f"Scimago {scimago}")
    if rankings:
        result += f" \\textbf{{({', '.join(rankings)})}}"

    # Add URL links if present
    urls = []
    if doi:
        urls.append(f"\\href{{https://doi.org/{doi}}}{{DOI}}")
    if url:
        urlname = entry.get('urlname', 'Link')
        urls.append(f"\\href{{{url}}}{{{urlname}}}")
    url2 = entry.get('url2', '')
    if url2:
        urlname2 = entry.get('urlname2', 'Link')
        urls.append(f"\\href{{{url2}}}{{{urlname2}}}")
    url3 = entry.get('url3', '')
    if url3:
        urlname3 = entry.get('urlname3', 'Link')
        urls.append(f"\\href{{{url3}}}{{{urlname3}}}")
    if urls:
        result += " " + " | ".join(urls)

    return result


def generate_latex_publications(entries, output_file='cv_academic/publications_generated.tex'):
    """Generate LaTeX publications file from BibTeX entries."""

    # Organize entries by category
    categories = defaultdict(list)

    for entry in entries:
        cat = entry.get('category', 'other').lower()
        categories[cat].append(entry)

    # Sort each category by year (descending)
    for cat in categories:
        categories[cat].sort(key=lambda x: int(x.get('year', '0')), reverse=True)

    # Category order and titles for LaTeX
    category_order = [
        ('journal', 'Journal Articles'),
        ('conference', 'Conference Proceedings'),
        ('book', 'Books and Edited Volumes'),
    ]

    lines = [
        "% Auto-generated publications list from publications.bib",
        "% Generated by generate_publications.py",
        "",
    ]

    # Generate Software first
    if 'software' in categories:
        lines.append("\\subsection{Software}")
        lines.append("\\begin{enumerate}[leftmargin=*, topsep=0pt, itemsep=4pt, label={[\\arabic*]}]")
        for entry in categories['software']:
            formatted = format_entry_latex(entry)
            lines.append(f"    \\item {formatted}")
            lines.append("")
        lines.append("\\end{enumerate}")
        lines.append("")

    # Generate Datasets and Benchmarks
    if 'dataset' in categories:
        lines.append("\\subsection{Datasets and Benchmarks}")
        lines.append("\\begin{enumerate}[leftmargin=*, topsep=0pt, itemsep=4pt, label={[\\arabic*]}]")
        for entry in categories['dataset']:
            formatted = format_entry_latex(entry)
            lines.append(f"    \\item {formatted}")
            lines.append("")
        lines.append("\\end{enumerate}")
        lines.append("")

    # Generate Journal Articles
    lines.append("\\subsection{Journal Articles}")
    lines.append("\\begin{enumerate}[leftmargin=*, topsep=0pt, itemsep=4pt, label={[\\arabic*]}]")

    if 'journal' in categories:
        for entry in categories['journal']:
            formatted = format_entry_latex(entry)
            lines.append(f"    \\item {formatted}")
            lines.append("")

    lines.append("\\end{enumerate}")
    lines.append("")

    # Generate Conference Proceedings
    lines.append("\\subsection{Conference Proceedings}")
    lines.append("\\begin{enumerate}[leftmargin=*, topsep=0pt, itemsep=4pt, label={[\\arabic*]}]")

    if 'conference' in categories:
        for entry in categories['conference']:
            formatted = format_entry_latex(entry)
            lines.append(f"    \\item {formatted}")
            lines.append("")

    lines.append("\\end{enumerate}")
    lines.append("")

    # Generate Books
    lines.append("\\subsection{Books and Edited Volumes}")
    lines.append("\\begin{enumerate}[leftmargin=*, topsep=0pt, itemsep=4pt, label={[\\arabic*]}]")

    if 'book' in categories:
        for entry in categories['book']:
            formatted = format_entry_latex(entry)
            lines.append(f"    \\item {formatted}")
            lines.append("")

    lines.append("\\end{enumerate}")

    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))

    print(f"Generated {output_file} with LaTeX publications")


def format_entry_readme(entry):
    """Compact APA-ish single-line format used in the README (no author underline,
    no CABS/NCT badges): 'Authors (year). Title. *Journal*, vol(number), pages.'"""
    authors = format_authors_apa(entry.get('author', ''), highlight_author='')
    year = entry.get('year', '')
    title = entry.get('title', '').replace('{', '').replace('}', '').replace('---', '—').replace('--', '–')
    journal = entry.get('journal', '')
    volume = entry.get('volume', '')
    number = entry.get('number', '')
    pages = entry.get('pages', '').replace('--', '–')
    note = entry.get('note', '')

    result = f"{authors} ({year}). {title}. *{journal}*"
    if volume:
        result += f", {volume}"
        if number:
            result += f"({number})"
    if pages:
        result += f", {pages}"
    result += "."
    if note:
        result += f" {note}."
    return result


def build_readme_clinical_trials_block(entries):
    """Build the README 'Clinical Trials (Most Recent)' section: for every trial,
    its single most-recent publication, trials ordered by that publication's year
    (desc), tie-broken by cancer-area order."""
    trials = defaultdict(list)
    for entry in entries:
        nct = entry.get('nct', '')
        if nct:
            trials[nct].append(entry)
    for nct in trials:
        trials[nct].sort(key=lambda x: int(x.get('year', '0')), reverse=True)

    ordered = sorted(
        (nct for nct in trials if nct in TRIAL_INFO),
        key=lambda nct: (-int(trials[nct][0].get('year', '0')),
                         CANCER_ORDER.index(TRIAL_INFO[nct][1]) if TRIAL_INFO[nct][1] in CANCER_ORDER else 99),
    )

    lines = ["## Clinical Trials (Most Recent)", ""]
    for nct in ordered:
        name = TRIAL_INFO[nct][0]
        most_recent = trials[nct][0]
        lines.append(f"ClinicalTrials.gov Identifier: **[NCT{nct}](https://clinicaltrials.gov/study/NCT{nct})** - {name}")
        lines.append(f"   * {format_entry_readme(most_recent)}")
        lines.append("")
    lines.append("[See Full List](clinical_trials.md)")
    return '\n'.join(lines)


def update_readme_clinical_trials(entries, readme_file='README.md'):
    """Splice the generated Clinical Trials block into README.md between the
    <!-- CLINICAL_TRIALS_START --> / <!-- CLINICAL_TRIALS_END --> sentinels."""
    start, end = '<!-- CLINICAL_TRIALS_START -->', '<!-- CLINICAL_TRIALS_END -->'
    with open(readme_file, 'r', encoding='utf-8') as f:
        text = f.read()
    if start not in text or end not in text:
        print(f"WARNING: sentinels not found in {readme_file}; skipping README clinical-trials update")
        return
    block = build_readme_clinical_trials_block(entries)
    pre = text.split(start)[0]
    post = text.split(end, 1)[1]
    new = f"{pre}{start}\n{block}\n{end}{post}"
    if new != text:
        with open(readme_file, 'w', encoding='utf-8') as f:
            f.write(new)
        print(f"Updated {readme_file} Clinical Trials (Most Recent) section")
    else:
        print(f"{readme_file} Clinical Trials section already current")


if __name__ == '__main__':
    entries = load_bibtex('publications.bib')
    generate_markdown(entries)
    generate_working_papers(entries)
    generate_clinical_trials(entries)
    generate_cabs_ranked(entries)
    generate_by_year(entries)
    generate_policy_citations(entries)
    generate_latex_publications(entries)
    update_readme_clinical_trials(entries)
