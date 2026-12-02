"""Refresh marked README sections using only public GitHub data."""
import base64
from collections import Counter
import datetime as dt
import html
import json
import os
from pathlib import Path
import re
import urllib.parse
import urllib.request

USER = 'ChazY11'
ROOT = Path(__file__).resolve().parents[1]
TOKEN = os.getenv('GH_TOKEN', '')

def api(path, **params):
    url = 'https://api.github.com' + path
    if params:
        url += '?' + urllib.parse.urlencode(params)
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'ChazY11-profile-refresh', 'X-GitHub-Api-Version': '2022-11-28'}
    if TOKEN:
        headers['Authorization'] = 'Bearer ' + TOKEN
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=25) as res:
        return json.load(res)

def replace(text, key, content):
    start, end = f'<!-- {key}:START -->', f'<!-- {key}:END -->'
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError(f'Invalid {key} markers')
    before, tail = text.split(start, 1)
    _, after = tail.split(end, 1)
    return before + start + '\n' + content + '\n' + end + after

def medradar():
    repo = api('/repos/ChazY11/medradar')
    if repo.get('private') or repo.get('visibility') != 'public':
        raise ValueError('MedRadar is not public')
    doc = api('/repos/ChazY11/medradar/readme')
    content = base64.b64decode(doc['content']).decode('utf-8')
    match = re.search(r'([\d,]+) events from (\w+) free public sources, event-date coverage (\d{4}[–-]\d{4}), snapshot (\d{4}-\d{2}-\d{2})', content)
    if not match:
        raise ValueError('No recognized dated MedRadar snapshot')
    events, sources, period, date = match.groups()
    sources = {'one':'1','two':'2','three':'3','four':'4','five':'5','six':'6','seven':'7','eight':'8','nine':'9','ten':'10'}.get(sources.lower(), sources)
    if not sources.isdigit():
        raise ValueError('Unrecognized source count')
    dt.date.fromisoformat(date)
    return f'| Evidence events | Public data sources | Historical coverage |\n| :--- | :--- | :--- |\n| **{int(events.replace(",", "")):,}** | **{sources}** | **{period}** |\n\n*Reported project snapshot: {date}.*'

def safe_title(title):
    return html.escape(title.replace('\n',' ').replace('\r',' ')).replace('[','&#91;').replace(']','&#93;').replace('|','&#124;').replace('@','&#64;').replace('!','&#33;').replace('`','&#96;').replace('*','&#42;').replace('_','&#95;')

def activity():
    repos = []
    for page in range(1, 11):
        batch = api(f'/users/{USER}/repos', type='owner', per_page=100, page=page)
        repos.extend(r for r in batch if not r.get('private') and not r.get('fork') and r.get('name','').lower()!=USER.lower())
        if len(batch) < 100:
            break
    else:
        raise ValueError('Repository pagination limit reached')
    langs = Counter(r['language'] for r in repos if r.get('language'))
    prs = api('/search/issues', q=f'author:{USER} is:pr is:merged is:public', sort='updated', order='desc', per_page=20)
    lines = [f'**{len(repos)}** public original project repositories · **{sum(r.get("stargazers_count", 0) for r in repos)}** stars across those repositories', '']
    if langs:
        lines += ['**Primary languages by repository:** ' + ' · '.join(f'{safe_title(k)} ({v})' for k,v in langs.most_common(6)), '']
    lines += ['**Recently updated merged public pull requests**', '']
    shown = 0
    for item in prs.get('items', []):
        if not item.get('pull_request', {}).get('merged_at'):
            continue
        url = item.get('html_url','')
        if not re.fullmatch(r'https://github\.com/[\w.-]+/[\w.-]+/pull/\d+', url):
            continue
        label = '/'.join(url.split('/')[3:5])
        repo = api('/repos/' + label)
        if repo.get('private') or repo.get('visibility') != 'public':
            continue
        lines.append(f'- [{safe_title(item["title"])}]({url}) — `{label}`')
        shown += 1
        if shown == 5:
            break
    if not shown:
        lines.append('No merged public pull requests returned by the API.')
    lines += ['', '[Public contribution history](https://github.com/ChazY11) · [All public pull requests](https://github.com/search?q=author%3AChazY11+is%3Apr+is%3Apublic&type=pullrequests)']
    return '\n'.join(lines)

def main():
    path = ROOT / 'README.md'
    text = path.read_text(encoding='utf-8')
    successes = 0
    for key, function in [('MEDRADAR', medradar), ('ACTIVITY', activity)]:
        try:
            text = replace(text, key, function())
            successes += 1
        except Exception as exc:
            print(f'{key}: refresh failed; keeping previous content ({type(exc).__name__})')
    if not successes:
        raise SystemExit('No sections updated')
    path.write_text(text, encoding='utf-8')

if __name__ == '__main__':
    main()
