"""Render an honest, theme-aware isometric city from GitHub daily counts.

Python standard library only. --refresh uses GITHUB_TOKEN; no credentials are stored.
"""
from __future__ import annotations
import argparse
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/contributions.json'
README = ROOT / 'README.md'
CITY_ASSETS = ROOT / 'assets/contribution-city'


def fetch_calendar():
    token = os.environ.get('GITHUB_TOKEN')
    if not token:
        raise RuntimeError('Set GITHUB_TOKEN to refresh, or omit --refresh to use the saved snapshot.')
    # Use GitHub's default rolling calendar to match the profile's date boundaries.
    query = '''
    query {
      user(login: "Alchemist-10") {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks { contributionDays { date contributionCount weekday } }
          }
        }
      }
    }
    '''
    request = urllib.request.Request(
        'https://api.github.com/graphql',
        data=json.dumps({'query': query}).encode(),
        headers={
            'Authorization': f'Bearer {token}',
            'User-Agent': 'Alchemist-10-profile-city',
            'Content-Type': 'application/json',
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get('errors'):
        raise RuntimeError('GitHub rejected the calendar query; keeping the previous snapshot.')
    return result['data']['user']['contributionsCollection']['contributionCalendar']


def validate(calendar):
    days = [d for w in calendar['weeks'] for d in w['contributionDays']]
    if not 350 <= len(days) <= 371:
        raise ValueError('Expected approximately one year of activity.')
    if len({d['date'] for d in days}) != len(days):
        raise ValueError('Duplicate calendar dates.')
    for day in days:
        datetime.strptime(day['date'], '%Y-%m-%d')
        if not isinstance(day['contributionCount'], int) or day['contributionCount'] < 0 or not 0 <= day['weekday'] <= 6:
            raise ValueError('Invalid day record.')
    # GitHub's headline total can exceed the sum of its published daily counts.
    total = calendar['totalContributions']
    if not isinstance(total, int) or total < sum(d['contributionCount'] for d in days):
        raise ValueError('GitHub total is lower than the sum of the daily counts.')
    return days


def city(calendar, theme):
    days = validate(calendar)
    dark = theme == 'dark'
    bg, ink, muted, line = ('#080808','#eeeeee','#a1a1a1','#343434') if dark else ('#fafafa','#151515','#666666','#c5c5c5')
    green, red, peak_red = ('#4ade80', '#ee595f', '#ff9aa0') if dark else ('#087b48', '#bf4750', '#ae102c')
    glow_opacity = '.9' if dark else '.65'
    total = calendar['totalContributions']
    mapped = sum(d['contributionCount'] for d in days)
    active = sum(d['contributionCount'] > 0 for d in days)
    peak = max(d['contributionCount'] for d in days)
    period = f"{days[0]['date']} / {days[-1]['date']}"
    coverage = f' The daily grid accounts for {mapped} of those contributions.' if mapped < total else ''
    map_note = f' / {mapped} MAPPED TO DAILY LOTS' if mapped < total else ''
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" id="still" width="1200" height="490" viewBox="0 0 1200 490" role="img" aria-labelledby="title desc"><title id="title">Alchemist-10 contribution city</title><desc id="desc">GitHub reports {total} contributions.{coverage} The daily grid spans {len(days)} days, with {active} active days. Each building is proportional to its daily count. Windows light up red or green, with a brighter red glow on the busiest days.</desc>',
         '<style>@keyframes lights-on{from{opacity:.14}to{opacity:1}}@media (prefers-reduced-motion:no-preference){svg:not(:target) .windows{animation:lights-on .85s ease-out var(--delay) both}}</style>',
         f'<defs><pattern id="hatch" width="4" height="4" patternUnits="userSpaceOnUse"><path d="M0 0L4 4" stroke="{ink}" stroke-width=".6"/></pattern>'
         '<filter id="peak-glow" x="-175%" y="-15%" width="450%" height="130%" color-interpolation-filters="sRGB"><feGaussianBlur stdDeviation="2.6"/></filter></defs>',
         f'<rect width="1200" height="490" fill="{bg}"/>',
         f'<g font-family="monospace" fill="{ink}"><text x="46" y="46" font-size="12" letter-spacing="3">A YEAR, BUILT ONE DAY AT A TIME</text><text x="46" y="85" font-size="28" font-weight="bold">CONTRIBUTION CITY</text><text x="1154" y="46" text-anchor="end" font-size="12" fill="{muted}">ALCHEMIST-10 / GITHUB</text><text x="1154" y="81" text-anchor="end" font-size="12" fill="{muted}">{period}</text></g>']
    buildings = []
    for week_index, week in enumerate(calendar['weeks']):
        for day in week['contributionDays']:
            x = 90 + week_index * 17.4 + day['weekday'] * 11
            y = 328 - week_index * 2.1 + day['weekday'] * 6.3
            count = day['contributionCount']
            s.append(f'<path d="M{x:.1f},{y:.1f}l10,-5 10,5 -10,5z" fill="{bg}" stroke="{line}" stroke-width=".7"/>')
            if not count:
                continue
            height = 125 * count / peak
            shape = f'<g><title>{day["date"]}: {count} contributions</title>'
            shape += f'<path d="M{x:.1f},{y-height:.1f}l10,5v{height:.1f}l-10,-5z" fill="{bg}" stroke="{ink}" stroke-width=".8"/>'
            shape += f'<path d="M{x+10:.1f},{y-height+5:.1f}l10,-5v{height:.1f}l-10,5z" fill="url(#hatch)" stroke="{ink}" stroke-width=".8"/>'
            shape += f'<path d="M{x:.1f},{y-height:.1f}l10,-5 10,5 -10,5z" fill="{ink}" stroke="{ink}" stroke-width=".6"/>'
            date_seed = sha256(day['date'].encode('ascii')).digest()[0]
            busiest = count == peak
            window = peak_red if busiest else (green, red)[date_seed % 2]
            levels = list(range(4, int(height) - 2, 9)) or [height / 2]
            window_paths = ''.join(f'M{x+2.5:.1f},{y+1.25-level:.1f}l4,2' for level in levels)
            stroke_width = min(2.9 if busiest else 2.3, height / 2)
            delay = .12 + week_index * .058 + day['weekday'] * .064
            shape += f'<g class="windows" style="--delay:{delay:.2f}s" fill="none">'
            if busiest:
                shape += (f'<path d="{window_paths}" stroke="{red}" stroke-width="6" '
                          f'opacity="{glow_opacity}" filter="url(#peak-glow)"/>')
            shape += f'<path d="{window_paths}" stroke="{window}" stroke-width="{stroke_width:.2f}"/></g>'
            buildings.append((y, shape + '</g>'))
    s.extend(shape for _, shape in sorted(buildings))
    s += [f'<path d="M46 392H1154" stroke="{line}"/>',f'<g font-family="monospace" fill="{ink}"><text x="46" y="426" font-size="28" font-weight="bold">{total}</text><text x="140" y="425" font-size="11" fill="{muted}">GITHUB CONTRIBUTIONS</text><text x="365" y="426" font-size="28" font-weight="bold">{active}</text><text x="435" y="425" font-size="11" fill="{muted}">ACTIVE DAYS</text><text x="660" y="426" font-size="28" font-weight="bold">{peak}</text><text x="730" y="425" font-size="11" fill="{muted}">BUSIEST DAY</text><text x="46" y="464" font-size="10" fill="{muted}">ONE LOT = ONE DAY / HEIGHT FOLLOWS DAILY COUNT{map_note} / REFRESHED WEEKLY</text></g></svg>']
    return ''.join(s)


def city_asset(theme, content):
    version = sha256(content.encode('utf-8')).hexdigest()[:12]
    return CITY_ASSETS / f'{theme}-{version}.svg'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refresh', action='store_true')
    args = parser.parse_args()
    calendar = fetch_calendar() if args.refresh else json.loads(DATA.read_text())
    validate(calendar)
    rendered = {theme:city(calendar,theme) for theme in ['dark','light']}
    readme = README.read_text(encoding='utf-8')
    updated_readme = readme
    assets = {}
    for theme, content in rendered.items():
        # A new filename avoids GitHub's cache for a previous version of the city.
        asset = city_asset(theme, content)
        assets[asset] = content
        pattern = rf'assets/contribution-city/{theme}-[0-9a-f]{{12}}\.svg(?=[#"])'
        url = asset.relative_to(ROOT).as_posix()
        updated_readme, links = re.subn(pattern, url, updated_readme)
        if not links:
            raise ValueError(f'No {theme} contribution city links found in README.md.')
    CITY_ASSETS.mkdir(parents=True, exist_ok=True)
    for asset, content in assets.items():
        if not asset.exists() or asset.read_bytes() != content.encode('utf-8'):
            asset.write_text(content, encoding='utf-8', newline='\n')
    if args.refresh:
        DATA.write_text(json.dumps(calendar,indent=2)+'\n', encoding='utf8')
    if updated_readme != readme:
        README.write_text(updated_readme, encoding='utf-8', newline='\n')
    for asset in CITY_ASSETS.glob('*.svg'):
        if asset not in assets and re.fullmatch(r'(dark|light)-[0-9a-f]{12}\.svg', asset.name):
            asset.unlink()
    print(f"Rendered city: {calendar['totalContributions']} actual contributions")


if __name__ == '__main__':
    main()
