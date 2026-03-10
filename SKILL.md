---
name: skill-web-search
description: Search external skill catalogs and return ranked skill candidates for a user query. Use when the user asks to find, compare, or recommend skills from skills marketplaces such as skillsmp.com and skills.sh.
---

# Skill Web Search

Search skills from `skillsmp.com` and `skills.sh` and return concise, source-linked results.

## Trust-First Policy

Apply trust checks before recommendation:

1. Keep only `https` links.
2. Reject obvious redirect/tracker links.
3. Reject suspicious keywords (for example `crack`, `bypass`, `exploit`).
4. Recommend only candidates above trust threshold.

Sort by:

1. `trust_score` (highest first)
2. query relevance
3. source diversity

## Workflow

1. Trigger this skill when the user explicitly asks for a skill recommendation or says they need a skill for a task.
2. Extract the task keyword query from user text.
3. Always run `scripts/search_skills.py --query "<query>"` before giving recommendations.
4. Use three-stage retrieval: API/JSON first, embedded page JSON second, anchor HTML parsing third.
5. Review returned candidates and keep the best matches.
6. Return results from both sources (`skillsmp` and `skills.sh`) when available.
7. If both sources return different top candidates, list both explicitly.
8. If no direct skill results are found, return no recommendation results.
9. Always include a security reminder warning users to review scripts before install.
10. Generate recommendation reasons from website review text first, then introduction text.
11. Include downloads, rating, and use-case in every recommendation item.
12. Best-effort metric mode: keep recommendation results even when downloads/rating are missing.

## Trigger Conditions

Trigger when user text includes skill-seeking intent, for example:

- "recommend a skill"
- "I need a skill for ..."
- "find skills for ..."
- "what skill should I use for ..."
- "推荐一个 skill"
- "帮我找 skill"
- "有没有 xxx 的 skill"
- "查一下 skills"

## Hard Trigger Rule

- Do not answer with manual recommendations before running the search script.
- If search is unavailable, explicitly say search could not run.

## Output Behavior

- Output results directly.
- Do not include execution narration such as "I will run..." or "I already executed...".
- Do not show command strings unless the user explicitly asks for them.
- Return in the user's language.

## Language Lock Rule (Mandatory)

- Detect response language from the user's latest recommendation request.
- Chinese request -> respond fully in Chinese.
- English request -> respond fully in English.
- Do not mix Chinese and English in narrative text within one recommendation response.
- Keep raw identifiers unchanged unless explicitly requested to translate:
  - skill `title`
  - `source` values (`skills.sh`, `skillsmp`)
  - `url`
  - metric token values such as `not available`, `official`, `missing`

## Output Format

Return results as a flat list:

- `title` - short name
- `source` - `skillsmp` or `skills.sh`
- `url` - direct link
- `why_match` - one short recommendation reason from review or intro summary
- `intro_excerpt` - short introduction extracted from the skill detail page
- `review_excerpt` - short review/comment excerpt extracted from the site page
- `downloads` - download/install usage metric if available
- `rating` - rating/score metric if available
- `downloads_source` - source of downloads metric (`official` or `missing`)
- `rating_source` - source of rating metric (`official` or `missing`)
- `use_case` - concise usage scenario derived from the skill introduction
- `trust_score` - numeric trust score
- `trust_reason` - short reason why it is considered trustworthy

Keep answers brief and useful.

Priority rule:

- Prefer showing at least one result from each source before adding extra items from the same source.
- Never fabricate skill names.
- Never fabricate or compute downloads/rating values.
- If downloads/rating are missing, keep the result and mark value as `not available`.
- Prefer review-based reasons; if no review exists, use introduction text.
- Do not put downloads/rating/use-case inside recommendation reason text.
- When returning multiple skills, add a bottom section named `站点精选` and recommend 1 skill per source from the returned list.
- Recommendation reason must clearly explain:
  - keyword match (why this matches user intent)
  - capability fit (from review/intro/seed evidence)
  - trust checks (why this is considered safer/trustworthy)

## Command

```bash
python scripts/search_skills.py --query "sql"
```

`--limit` means per-source count.  
Example: `--limit 2` returns up to 2 from `skills.sh` and 2 from `skillsmp`.

Language control:

```bash
python scripts/search_skills.py --query "ui design" --lang auto
```

`--lang` supports `auto`, `zh`, `en` (default `auto`).

Optional JSON output:

```bash
python scripts/search_skills.py --query "sql" --json
```

