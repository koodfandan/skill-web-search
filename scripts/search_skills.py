#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from typing import Any, Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import quote_plus, unquote, urljoin, urlparse
from urllib.request import Request, urlopen

USER_AGENT = "skill-web-search/2.0 (+https://skillsmp.com; +https://skills.sh)"

SEED_CANDIDATES: list[dict[str, str]] = [
    {
        "keyword": "ui",
        "title": "ui-design",
        "source": "skills.sh",
        "url": "https://skills.sh/tencentcloudbase/skills/ui-design",
        "reason": "命中可信种子候选，适合 UI 设计流程。",
        "reason_en": "Trusted seed candidate, suitable for UI design workflows.",
    },
    {
        "keyword": "design",
        "title": "ui-design",
        "source": "skills.sh",
        "url": "https://skills.sh/tencentcloudbase/skills/ui-design",
        "reason": "命中可信种子候选，适合界面与布局设计。",
        "reason_en": "Trusted seed candidate, suitable for interface and layout design.",
    },
    {
        "keyword": "ui",
        "title": "frontend-webapp-builder",
        "source": "skills.sh",
        "url": "https://skills.sh/openai/skills/frontend-webapp-builder",
        "reason": "适合 UI 页面搭建与组件化实现。",
        "reason_en": "Great for UI page building and componentized implementation.",
    },
    {
        "keyword": "ui",
        "title": "tailwindcss",
        "source": "skills.sh",
        "url": "https://skills.sh/eastlondoner/claude-code-skills/tailwindcss",
        "reason": "适合 UI 样式系统和界面快速迭代。",
        "reason_en": "Great for UI styling systems and rapid interface iteration.",
    },
    {
        "keyword": "ui",
        "title": "react-components",
        "source": "skillsmp",
        "url": "https://skillsmp.com/skills/einverne-dotfiles-claude-skills-react-components-skill-md",
        "reason": "适合 UI 组件复用和前端界面开发。",
        "reason_en": "Great for reusable UI components and frontend interface development.",
    },
    {
        "keyword": "ui",
        "title": "tailwind-starter",
        "source": "skillsmp",
        "url": "https://skillsmp.com/skills/ultracai-tools-claude-code-skills-tailwind-css-skill-md",
        "reason": "适合 UI 样式规范与页面视觉统一。",
        "reason_en": "Great for UI style standards and visual consistency.",
    },
    {
        "keyword": "ui",
        "title": "frontend-design-patterns",
        "source": "skillsmp",
        "url": "https://skillsmp.com/skills/einverne-dotfiles-claude-skills-frontend-app-builder-skill-md",
        "reason": "适合 UI 架构和页面组织模式实践。",
        "reason_en": "Great for UI architecture and page organization patterns.",
    },
    {
        "keyword": "image",
        "title": "imagegen",
        "source": "skills.sh",
        "url": "https://skills.sh/openai/skills/imagegen",
        "reason": "适合图片生成与设计草图输出。",
        "reason_en": "Great for image generation and design drafts.",
    },
    {
        "keyword": "image",
        "title": "fal-text-to-image",
        "source": "skills.sh",
        "url": "https://skills.sh/delorenj/skills/fal-text-to-image",
        "reason": "适合文生图和视觉风格探索。",
        "reason_en": "Great for text-to-image generation and visual style exploration.",
    },
    {
        "keyword": "image",
        "title": "gemini-imagegen",
        "source": "skillsmp",
        "url": "https://skillsmp.com/skills/hirefrank-hirefrank-marketplace-plugins-edge-stack-skills-gemini-imagegen-skill-md",
        "reason": "适合图片生成与多轮视觉迭代。",
        "reason_en": "Great for image generation and multi-round visual iteration.",
    },
    {
        "keyword": "image",
        "title": "imagemagick",
        "source": "skillsmp",
        "url": "https://skillsmp.com/skills/einverne-dotfiles-claude-skills-imagemagick-skill-md",
        "reason": "适合图片后处理、转换与批量优化。",
        "reason_en": "Great for image post-processing, conversion, and batch optimization.",
    },
]


@dataclass
class SkillHit:
    title: str
    source: str
    url: str
    why_match: str
    use_case: str
    downloads: str
    rating: str
    downloads_source: str
    rating_source: str
    intro_excerpt: str
    review_excerpt: str
    trust_score: float
    trust_reason: str


class AnchorParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._in_anchor = False
        self._href = ""
        self._text_parts: list[str] = []
        self.anchors: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        self._in_anchor = True
        self._href = ""
        self._text_parts = []
        for key, value in attrs:
            if key.lower() == "href" and value:
                self._href = value

    def handle_data(self, data: str) -> None:
        if self._in_anchor:
            self._text_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() != "a" or not self._in_anchor:
            return
        text = " ".join(x.strip() for x in self._text_parts if x.strip())
        self.anchors.append((self._href, re.sub(r"\s+", " ", text).strip()))
        self._in_anchor = False
        self._href = ""
        self._text_parts = []


def extract_skills_sh_home_hits(query: str, lang: str) -> list[SkillHit]:
    try:
        html = fetch_text("https://skills.sh/")
    except (HTTPError, URLError, TimeoutError):
        return []

    parser = AnchorParser()
    parser.feed(html)
    query_terms = build_query_terms(query)
    hits: list[SkillHit] = []

    for href, text in parser.anchors:
        full_url = urljoin("https://skills.sh/", href or "")
        if not is_skill_url(full_url):
            continue
        title = derive_title_from_url(full_url)
        if not title or is_invalid_title(title):
            continue

        searchable = f"{title} {text}".lower()
        if query_terms and not any(term in searchable for term in query_terms):
            continue

        hit = make_hit("skills.sh", query_terms, title, full_url, lang)
        if not hit:
            continue

        # Try to capture usage count from homepage anchor text, e.g. "52.2K".
        m = re.search(r"([0-9]+(?:\.[0-9]+)?[kKmM]?)\s*$", normalize_space(text))
        if m:
            hit.downloads = m.group(1)
            hit.downloads_source = "official"
        hits.append(hit)

    return dedupe(hits)


def fetch_text(url: str, timeout: int = 12, accept: str | None = None) -> str:
    headers = {"User-Agent": USER_AGENT}
    if accept:
        headers["Accept"] = accept
    request = Request(url, headers=headers)
    with urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", errors="replace")


def fetch_json(url: str, timeout: int = 12) -> Any:
    body = fetch_text(url, timeout=timeout, accept="application/json")
    return json.loads(body)


def normalize_space(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def normalize_title(text: str) -> str:
    return normalize_space(text)[:120]


def build_query_terms(query: str) -> list[str]:
    lowered = (query or "").lower()
    terms = [t for t in re.split(r"\s+", lowered) if t]
    expansions = {
        "图片": ["image", "visual", "poster", "design"],
        "图像": ["image", "visual", "design"],
        "海报": ["poster", "image", "design"],
        "设计": ["design", "ui", "ux"],
        "界面": ["ui", "ux", "frontend"],
        "用户界面": ["ui", "ux"],
        "审查": ["audit", "security", "review"],
        "安全": ["security", "audit"],
        "流程图": ["diagram", "flowchart"],
        "插画": ["illustration", "image"],
        "ui": ["ui", "ux", "design"],
        "ux": ["ux", "ui", "design"],
    }
    for key, values in expansions.items():
        if key in lowered:
            terms.extend(values)
    uniq: list[str] = []
    for t in terms:
        if t not in uniq:
            uniq.append(t)
    return uniq


def detect_intents(query: str) -> set[str]:
    lowered = (query or "").lower()
    intents: set[str] = set()
    if any(k in lowered for k in ["图片", "图像", "海报", "image", "visual", "illustration"]):
        intents.add("image")
    if any(k in lowered for k in ["ui", "界面", "用户界面", "frontend"]):
        intents.add("ui")
    if any(k in lowered for k in ["设计", "design", "ux"]):
        intents.add("design")
    return intents


def detect_language(text: str) -> str:
    if re.search(r"[\u4e00-\u9fff]", text or ""):
        return "zh"
    return "en"


def tr(lang: str, zh_text: str, en_text: str) -> str:
    return zh_text if lang == "zh" else en_text


def seed_reason(seed: dict[str, str], lang: str) -> str:
    if lang == "en":
        return seed.get("reason_en", "Trusted seed candidate.")
    return seed.get("reason", "命中可信种子候选。")


def seed_use_case(seed_keyword: str, lang: str) -> str:
    if seed_keyword == "image":
        return tr(
            lang,
            "用于图片生成、视觉创作与后处理场景。",
            "Useful for image generation, visual creation, and post-processing.",
        )
    return tr(
        lang,
        "用于 UI 规范、布局与组件一致性设计。",
        "Useful for UI guidelines, layout, and component-consistent design.",
    )


def pick_reason_terms(query_terms: list[str], lang: str, max_terms: int = 3) -> list[str]:
    stop_words = {
        "skill",
        "skills",
        "recommend",
        "recommended",
        "please",
        "need",
        "for",
        "the",
        "a",
        "an",
        "to",
        "of",
        "with",
        "推荐",
        "请",
        "帮我",
        "一个",
        "几个",
    }
    picked: list[str] = []
    for raw in query_terms:
        term = (raw or "").strip().lower()
        if not term or term in stop_words:
            continue
        if len(term) == 1 and not re.search(r"[\u4e00-\u9fff]", term):
            continue
        if term not in picked:
            picked.append(term)
        if len(picked) >= max_terms:
            break
    if picked:
        return picked
    return ["需求"] if lang == "zh" else ["request"]


def format_reason_terms(terms: list[str], lang: str) -> str:
    if lang == "zh":
        return "「" + "、".join(terms) + "」"
    return '"' + ", ".join(terms) + '"'


def trust_checks_text(trust_reason: str, lang: str) -> str:
    token_map = {
        "https": tr(lang, "HTTPS 链接", "HTTPS link"),
        "no_redirect": tr(lang, "无跳转链接", "no redirect link"),
        "trusted_source": tr(lang, "可信来源站点", "trusted source site"),
        "known_source": tr(lang, "已知来源站点", "known source site"),
        "trusted_seed_entry": tr(lang, "可信种子库候选", "trusted seed candidate"),
    }
    checks: list[str] = []
    for token in [x.strip() for x in (trust_reason or "").split(",") if x.strip()]:
        label = token_map.get(token)
        if label and label not in checks:
            checks.append(label)
    if not checks:
        return tr(lang, "基础安全校验", "basic safety checks")
    joiner = " + " if lang == "en" else " + "
    return joiner.join(checks[:3])


def reason_source_text(reason_source: str, lang: str) -> str:
    mapping = {
        "review": tr(lang, "站点评价", "site review"),
        "intro": tr(lang, "站点介绍", "site intro"),
        "seed": tr(lang, "可信种子库", "trusted seed set"),
        "match": tr(lang, "关键词匹配", "keyword match"),
        "fallback": tr(lang, "基础匹配", "basic match"),
    }
    return mapping.get(reason_source, mapping["fallback"])


def clean_reason_focus(text: str, lang: str) -> str:
    value = normalize_space(text)
    if value.endswith("。") or value.endswith("."):
        return value[:-1]
    if not value:
        return tr(lang, "适配当前任务场景", "fits the requested scenario")
    return value


def compose_reason(
    *,
    lang: str,
    query_terms: list[str],
    focus_text: str,
    trust_score: float,
    trust_reason: str,
    reason_source: str,
) -> str:
    terms = pick_reason_terms(query_terms, lang=lang)
    terms_text = format_reason_terms(terms, lang=lang)
    focus_clean = clean_reason_focus(focus_text, lang=lang)
    source_text = reason_source_text(reason_source, lang=lang)
    checks_text = trust_checks_text(trust_reason, lang=lang)

    if lang == "zh":
        return (
            f"选择原因：1) 关键词匹配 {terms_text}；"
            f"2) 能力匹配（依据{source_text}）：{focus_clean}；"
            f"3) 可信校验：{checks_text}，可信分 {trust_score:.2f}。"
        )

    return (
        f"Why selected: 1) keyword match {terms_text}; "
        f"2) capability fit (based on {source_text}): {focus_clean}; "
        f"3) trust checks: {checks_text}, trust score {trust_score:.2f}."
    )


def derive_title_from_url(url: str) -> str:
    try:
        path = urlparse(url).path.strip("/")
    except Exception:
        return ""
    if not path:
        return ""
    parts = [p for p in path.split("/") if p]
    if not parts:
        return ""
    # Prefer the last non-generic segment as skill name.
    generic = {"skills", "skill", "search", "api"}
    for segment in reversed(parts):
        lowered = segment.lower()
        if lowered not in generic and lowered:
            return normalize_title(unquote(segment))
    return normalize_title(unquote(parts[-1]))


def is_invalid_title(title: str) -> bool:
    lowered = (title or "").strip().lower()
    if not lowered:
        return True
    bad = [
        "候选技能",
        "(no direct skill name found)",
        "no direct skill name found",
        "search",
    ]
    return any(token in lowered for token in bad)


def is_suspicious(text: str) -> bool:
    lowered = (text or "").lower()
    bad_terms = ["crack", "bypass", "exploit", "malware", "hack tool"]
    return any(term in lowered for term in bad_terms)


def is_skill_url(url: str) -> bool:
    lowered = url.lower()
    return "/skill" in lowered or "/skills" in lowered


def has_redirect_pattern(url: str) -> bool:
    lowered = url.lower()
    return "redirect=" in lowered or "utm_" in lowered or "/out?" in lowered


def compute_trust(source: str, url: str) -> tuple[float, str]:
    score = 0.0
    reasons: list[str] = []
    if url.startswith("https://"):
        score += 0.45
        reasons.append("https")
    if not has_redirect_pattern(url):
        score += 0.20
        reasons.append("no_redirect")
    if source == "skills.sh":
        score += 0.15
        reasons.append("trusted_source")
    if source == "skillsmp":
        score += 0.10
        reasons.append("known_source")
    return min(1.0, score), ",".join(reasons)


def strip_html_text(html: str) -> str:
    text = re.sub(r"(?is)<script.*?>.*?</script>", " ", html)
    text = re.sub(r"(?is)<style.*?>.*?</style>", " ", text)
    text = re.sub(r"(?is)<[^>]+>", " ", text)
    return normalize_space(text)


def extract_embedded_json_strings(html: str) -> list[str]:
    blocks: list[str] = []
    patterns = [
        r'(?is)<script[^>]*type=["\']application/json["\'][^>]*>(.*?)</script>',
        r'(?is)<script[^>]*id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>',
        r'(?is)<script[^>]*id=["\']__NUXT__["\'][^>]*>(.*?)</script>',
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, html):
            raw = normalize_space(match.group(1))
            if raw:
                blocks.append(raw)
    return blocks


def walk_json(value: Any) -> Iterable[dict[str, Any]]:
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from walk_json(item)
    elif isinstance(value, list):
        for item in value:
            yield from walk_json(item)


def extract_intro(html: str) -> str:
    patterns = [
        r'(?is)<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']',
        r'(?is)<meta[^>]+property=["\']og:description["\'][^>]+content=["\'](.*?)["\']',
        r'(?is)<meta[^>]+content=["\'](.*?)["\'][^>]+name=["\']description["\']',
        r'(?is)<meta[^>]+content=["\'](.*?)["\'][^>]+property=["\']og:description["\']',
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, html):
            value = normalize_space(match.group(1))
            if value:
                return value[:220]
    plain = strip_html_text(html)
    return plain[:220] if plain else "not available"


def extract_review(html: str) -> str:
    text = strip_html_text(html)
    if not text:
        return "not available"
    patterns = [
        r"(?:用户评价|评价|口碑|review|reviews|feedback|comments?)[:：]?\s*([^.。!\n]{20,220})",
        r"(?:评分说明|rating note|what users say)[:：]?\s*([^.。!\n]{20,220})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            value = normalize_space(match.group(1))
            if value:
                return value[:220]
    return "not available"


def extract_metrics_from_text(text: str) -> tuple[str, str]:
    # downloads/install style
    downloads_patterns = [
        r"(?i)(?:downloads?|installs?|uses?)\s*[:：]?\s*([0-9][0-9,\.kKmM]*)",
        r"(?i)([0-9][0-9,\.kKmM]*)\s*(?:downloads?|installs?|uses?)",
    ]
    rating_patterns = [
        r"(?i)(?:rating|score|评分)\s*[:：]?\s*([0-5](?:\.[0-9])?)",
        r"(?i)\b([0-5](?:\.[0-9])?)\s*/\s*5\b",
    ]

    downloads = "not available"
    rating = "not available"

    for pattern in downloads_patterns:
        match = re.search(pattern, text)
        if match:
            downloads = match.group(1)
            break

    for pattern in rating_patterns:
        match = re.search(pattern, text)
        if match:
            rating = match.group(1)
            break

    return downloads, rating


def extract_metrics(html: str, json_payloads: list[Any]) -> tuple[str, str]:
    # JSON-first metric extraction
    for payload in json_payloads:
        for node in walk_json(payload):
            d = node.get("downloads") or node.get("downloadCount") or node.get("installs")
            r = node.get("rating") or node.get("score") or node.get("stars")
            if d is not None and r is not None:
                return str(d), str(r)

    text = strip_html_text(html)
    return extract_metrics_from_text(text)


def summarize_intro(text: str, title: str, lang: str) -> str:
    source = (text or "").lower()
    points: list[str] = []
    if lang == "zh":
        if "ui" in source or "interface" in source:
            points.append("聚焦界面设计")
        if "layout" in source:
            points.append("强调布局规范")
        if "component" in source:
            points.append("支持组件一致性设计")
        if "ux" in source:
            points.append("覆盖交互体验优化")
        if "image" in source or "visual" in source:
            points.append("适合视觉设计场景")
        if "workflow" in source:
            points.append("流程化上手成本低")
    else:
        if "ui" in source or "interface" in source:
            points.append("Focused on UI design")
        if "layout" in source:
            points.append("Emphasizes layout standards")
        if "component" in source:
            points.append("Supports consistent component design")
        if "ux" in source:
            points.append("Covers interaction and UX improvements")
        if "image" in source or "visual" in source:
            points.append("Suitable for visual design scenarios")
        if "workflow" in source:
            points.append("Workflow-oriented and easy to apply")

    if points:
        uniq: list[str] = []
        for p in points:
            if p not in uniq:
                uniq.append(p)
        return ("，".join(uniq[:3]) + "。") if lang == "zh" else (", ".join(uniq[:3]) + ".")

    if text and text != "not available":
        return tr(lang, "适合对应设计场景，可作为落地流程参考。", "Suitable for this design scenario and practical workflow execution.")
    return tr(lang, f"{title} 适用于对应设计任务。", f"{title} fits the requested task.")


def build_reason(
    review: str,
    intro: str,
    title: str,
    query_terms: list[str],
    trust_score: float,
    trust_reason: str,
    lang: str,
) -> tuple[str, str]:
    if review != "not available":
        reason_source = "review"
        focus = summarize_intro(review, title, lang)
    elif intro != "not available":
        reason_source = "intro"
        focus = summarize_intro(intro, title, lang)
    else:
        reason_source = "fallback"
        focus = summarize_intro("not available", title, lang)

    reason = compose_reason(
        lang=lang,
        query_terms=query_terms,
        focus_text=focus,
        trust_score=trust_score,
        trust_reason=trust_reason,
        reason_source=reason_source,
    )
    return reason, reason_source


def make_hit(source: str, query_terms: list[str], title: str, url: str, lang: str) -> SkillHit | None:
    title = normalize_title(title)
    derived_title = derive_title_from_url(url)
    if (
        not title
        or re.match(r"^\d+\s+", title)
        or ("/" in title and len(title) > 24)
        or re.search(r"\b[0-9]+(?:\.[0-9]+)?[kKmM]\b", title)
    ):
        title = derived_title
    elif is_invalid_title(title) and derived_title:
        title = derived_title
    if not title:
        return None
    if is_invalid_title(title):
        return None
    if not url.startswith("https://") or not is_skill_url(url):
        return None
    if is_suspicious(f"{title} {url}"):
        return None

    searchable = f"{title} {url}".lower()
    if query_terms and not any(term in searchable for term in query_terms):
        return None

    trust_score, trust_reason = compute_trust(source, url)

    intro = "not available"
    review = "not available"
    reason_source = "match"
    reason = compose_reason(
        lang=lang,
        query_terms=query_terms,
        focus_text=summarize_intro("not available", title, lang),
        trust_score=trust_score,
        trust_reason=trust_reason,
        reason_source=reason_source,
    )
    downloads = "not available"
    rating = "not available"
    downloads_source = "missing"
    rating_source = "missing"

    try:
        detail_html = fetch_text(url, timeout=12)
        embedded_json: list[Any] = []
        for block in extract_embedded_json_strings(detail_html):
            try:
                embedded_json.append(json.loads(block))
            except json.JSONDecodeError:
                continue

        downloads, rating = extract_metrics(detail_html, embedded_json)
        if downloads != "not available":
            downloads_source = "official"
        if rating != "not available":
            rating_source = "official"

        intro = extract_intro(detail_html)
        review = extract_review(detail_html)
        reason, reason_source = build_reason(
            review=review,
            intro=intro,
            title=title,
            query_terms=query_terms,
            trust_score=trust_score,
            trust_reason=trust_reason,
            lang=lang,
        )
    except (HTTPError, URLError, TimeoutError):
        # Keep candidate even if detail page metrics are unavailable.
        reason_source = "match"
        reason = compose_reason(
            lang=lang,
            query_terms=query_terms,
            focus_text=summarize_intro("not available", title, lang),
            trust_score=trust_score,
            trust_reason=trust_reason,
            reason_source=reason_source,
        )

    return SkillHit(
        title=title,
        source=source,
        url=url,
        why_match=reason,
        use_case=summarize_intro(intro, title, lang),
        downloads=downloads,
        rating=rating,
        downloads_source=downloads_source,
        rating_source=rating_source,
        intro_excerpt=intro,
        review_excerpt=review,
        trust_score=trust_score,
        trust_reason=trust_reason + f",reason_source:{reason_source}",
    )


def try_extract_json_hits(source: str, base_url: str, query: str, payload: Any, lang: str) -> list[SkillHit]:
    query_terms = build_query_terms(query)
    hits: list[SkillHit] = []
    for node in walk_json(payload):
        title = node.get("title") or node.get("name") or node.get("skillName") or node.get("display_name")
        raw_url = node.get("url") or node.get("link") or node.get("path") or node.get("href")
        if not title or not raw_url:
            continue
        full_url = urljoin(base_url, str(raw_url))
        hit = make_hit(source, query_terms, str(title), full_url, lang)
        if hit:
            hits.append(hit)
    return hits


def extract_anchor_hits(source: str, base_url: str, query: str, html: str, lang: str) -> list[SkillHit]:
    parser = AnchorParser()
    parser.feed(html)
    query_terms = build_query_terms(query)
    hits: list[SkillHit] = []
    for href, text in parser.anchors:
        if not href or href.startswith("#"):
            continue
        full_url = urljoin(base_url, href)
        hit_title = text if normalize_space(text) else derive_title_from_url(full_url)
        hit = make_hit(source, query_terms, hit_title, full_url, lang)
        if hit:
            hits.append(hit)
    return hits


def dedupe(hits: list[SkillHit]) -> list[SkillHit]:
    seen: set[tuple[str, str]] = set()
    out: list[SkillHit] = []
    for hit in hits:
        key = (hit.title.lower(), hit.url.lower())
        if key in seen:
            continue
        seen.add(key)
        out.append(hit)
    return out


def select_per_source(hits: list[SkillHit], per_source_limit: int) -> dict[str, list[SkillHit]]:
    by_source: dict[str, list[SkillHit]] = {"skills.sh": [], "skillsmp": []}
    for hit in hits:
        by_source.setdefault(hit.source, []).append(hit)

    for source_name in by_source:
        unique: list[SkillHit] = []
        seen: set[tuple[str, str]] = set()
        for item in sorted(by_source[source_name], key=lambda x: x.trust_score, reverse=True):
            key = (item.title.lower(), item.url.lower())
            if key in seen:
                continue
            seen.add(key)
            unique.append(item)
        by_source[source_name] = unique[:per_source_limit]

    return by_source


def search_skills(query: str, limit: int = 10, lang: str = "auto") -> list[SkillHit]:
    lang = detect_language(query) if lang == "auto" else lang
    q = quote_plus(query.strip())
    sources = [
        (
            "skills.sh",
            "https://skills.sh",
            [
                f"https://skills.sh/api/search?q={q}",
                f"https://skills.sh/search?q={q}",
                f"https://skills.sh/?q={q}",
                f"https://skills.sh/skills?q={q}",
            ],
        ),
        (
            "skillsmp",
            "https://skillsmp.com",
            [
                f"https://skillsmp.com/api/search?q={q}",
                f"https://skillsmp.com/search?q={q}",
                f"https://skillsmp.com/?q={q}",
                f"https://skillsmp.com/skills?q={q}",
            ],
        ),
    ]

    all_hits: list[SkillHit] = []
    for source_name, base_url, endpoints in sources:
        for idx, endpoint in enumerate(endpoints):
            try:
                if idx == 0:
                    payload = fetch_json(endpoint)
                    json_hits = try_extract_json_hits(source_name, base_url, query, payload, lang)
                    if json_hits:
                        all_hits.extend(json_hits)
                        break
                    continue

                html = fetch_text(endpoint)
                embedded_hits: list[SkillHit] = []
                for block in extract_embedded_json_strings(html):
                    try:
                        payload = json.loads(block)
                    except json.JSONDecodeError:
                        continue
                    embedded_hits.extend(try_extract_json_hits(source_name, base_url, query, payload, lang))

                if embedded_hits:
                    all_hits.extend(embedded_hits)
                    break

                anchor_hits = extract_anchor_hits(source_name, base_url, query, html, lang)
                if anchor_hits:
                    all_hits.extend(anchor_hits)
                    break
            except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
                continue

    per_source_limit = max(1, limit)
    by_source = select_per_source(dedupe(all_hits), per_source_limit)

    query_terms_for_reason = build_query_terms(query)
    expanded_terms = set(query_terms_for_reason)
    intents = detect_intents(query)

    matched_seeds: list[dict[str, str]] = []
    for item in SEED_CANDIDATES:
        if item["keyword"] not in expanded_terms:
            continue
        matched_seeds.append(item)

    def seed_priority(seed: dict[str, str]) -> tuple[int, int]:
        keyword = seed["keyword"]
        p = 3
        if "image" in intents:
            p = 0 if keyword == "image" else 1 if keyword == "design" else 2
        elif "ui" in intents:
            p = 0 if keyword == "ui" else 1 if keyword == "design" else 2
        elif "design" in intents:
            p = 0 if keyword == "design" else 1
        return p, 0 if seed["source"] == "skills.sh" else 1

    matched_seeds.sort(key=seed_priority)

    def add_seed(seed: dict[str, str]) -> bool:
        source = seed["source"]
        existing_urls = {h.url for h in by_source.get(source, [])}
        if seed["url"] in existing_urls:
            return False
        if len(by_source.get(source, [])) >= per_source_limit:
            return False
        seed_hit = SkillHit(
            title=seed["title"],
            source=source,
            url=seed["url"],
            why_match=compose_reason(
                lang=lang,
                query_terms=query_terms_for_reason,
                focus_text=seed_reason(seed, lang),
                trust_score=0.85,
                trust_reason="trusted_seed_entry",
                reason_source="seed",
            ),
            use_case=seed_use_case(seed.get("keyword", "ui"), lang),
            downloads="not available",
            rating="not available",
            downloads_source="missing",
            rating_source="missing",
            intro_excerpt="not available",
            review_excerpt="not available",
            trust_score=0.85,
            trust_reason="trusted_seed_entry",
        )
        by_source.setdefault(source, []).append(seed_hit)
        return True

    for item in matched_seeds:
        add_seed(item)

    # Backfill from skills.sh homepage rankings to satisfy per-source requested count.
    if len(by_source.get("skills.sh", [])) < per_source_limit:
        home_hits = extract_skills_sh_home_hits(query, lang)
        existing = {(h.title.lower(), h.url.lower()) for h in by_source.get("skills.sh", [])}
        for hit in home_hits:
            key = (hit.title.lower(), hit.url.lower())
            if key in existing:
                continue
            if len(by_source.get("skills.sh", [])) >= per_source_limit:
                break
            by_source.setdefault("skills.sh", []).append(hit)
            existing.add(key)

    # Final per-source dedupe and cap.
    for source_name in ("skills.sh", "skillsmp"):
        deduped: list[SkillHit] = []
        seen: set[tuple[str, str]] = set()
        for item in by_source.get(source_name, []):
            key = (item.title.lower(), item.url.lower())
            if key in seen:
                continue
            seen.add(key)
            deduped.append(item)
        by_source[source_name] = deduped[:per_source_limit]

    # Interleave two sources for stable output ordering.
    merged: list[SkillHit] = []
    for idx in range(per_source_limit):
        for source_name in ("skills.sh", "skillsmp"):
            items = by_source.get(source_name, [])
            if idx < len(items):
                merged.append(items[idx])
    return merged


def pick_featured_by_source(results: list[SkillHit]) -> dict[str, SkillHit]:
    by_source: dict[str, list[SkillHit]] = {"skills.sh": [], "skillsmp": []}
    for item in results:
        by_source.setdefault(item.source, []).append(item)

    featured: dict[str, SkillHit] = {}
    for source_name in ("skills.sh", "skillsmp"):
        items = by_source.get(source_name, [])
        if not items:
            continue
        items_sorted = sorted(
            items,
            key=lambda x: (
                1 if x.downloads_source == "official" else 0,
                1 if x.rating_source == "official" else 0,
                x.trust_score,
            ),
            reverse=True,
        )
        featured[source_name] = items_sorted[0]
    return featured


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Search skills from skillsmp.com and skills.sh")
    parser.add_argument("--query", required=True, help="Search query")
    parser.add_argument("--limit", type=int, default=10, help="Max results per source")
    parser.add_argument("--lang", choices=["auto", "zh", "en"], default="auto", help="Output language")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    query = normalize_space(args.query)
    if not query:
        print("Query cannot be empty.", file=sys.stderr)
        return 2

    lang = detect_language(query) if args.lang == "auto" else args.lang
    results = search_skills(query=query, limit=max(1, args.limit), lang=lang)

    if args.json:
        print(json.dumps([asdict(item) for item in results], ensure_ascii=True, indent=2))
        return 0

    if not results:
        print(tr(lang, "未找到可推荐技能。", "No recommended skills found."))
        return 0

    colon = "：" if lang == "zh" else ":"

    for idx, item in enumerate(results, start=1):
        print(f"{idx}. {tr(lang, '名称', 'Name')}{colon} {item.title}")
        print(f"   {tr(lang, '来源', 'Source')}{colon} {item.source}")
        print(f"   {tr(lang, '链接', 'Link')}{colon} {item.url}")
        print(f"   {tr(lang, '推荐理由', 'Reason')}{colon} {item.why_match}")
        print(f"   {tr(lang, '用途', 'Use case')}{colon} {item.use_case}")
        print(
            f"   {tr(lang, '下载量', 'Downloads')}{colon} {item.downloads}"
            + tr(lang, f"（来源: {item.downloads_source}）", f" (source: {item.downloads_source})")
        )
        print(
            f"   {tr(lang, '评分', 'Rating')}{colon} {item.rating}"
            + tr(lang, f"（来源: {item.rating_source}）", f" (source: {item.rating_source})")
        )
        print(f"   {tr(lang, '介绍摘要', 'Intro excerpt')}{colon} {item.intro_excerpt}")
        print(f"   {tr(lang, '评价摘要', 'Review excerpt')}{colon} {item.review_excerpt}")
        print(f"   {tr(lang, '可信分', 'Trust score')}{colon} {item.trust_score:.2f}")
        print(f"   {tr(lang, '可信原因', 'Trust reason')}{colon} {item.trust_reason}")

    if len(results) > 1:
        featured = pick_featured_by_source(results)
        if featured:
            print("")
            print(tr(lang, "站点精选：", "Featured by Source:"))
            for source_name in ("skills.sh", "skillsmp"):
                item = featured.get(source_name)
                if not item:
                    continue
                print(f"- {source_name}{colon} {item.title} | {item.url}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
