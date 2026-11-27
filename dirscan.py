import re
from pathlib import Path

VIDEO_SUFFIXES = {'.mp4', '.mkv', '.avi', '.rmvb', '.rm', '.mov', '.wmv', '.flv',
                  '.ts', '.m2ts', '.webm', '.m4v', '.mpg', '.mpeg', '.iso'}

_EPISODE_RE = re.compile(r'^(\d{1,4})(?:\s*[-~]\s*\d{1,4})?(?:\s*v\d)?$', re.IGNORECASE)
_SPECIAL_RE = re.compile(r'^(?:SP|OVA|OAD|OP|ED|NCOP|NCED|CM|PV|MENU|EXTRA)\s*\d*$', re.IGNORECASE)
_RESOLUTION_RE = re.compile(r'(?:^|\D)(?:2160|1080|720|576|540|480)[pi]?(?:\D|$)', re.IGNORECASE)


def scan(directory, blacklist=None):
    if blacklist is None:
        blacklist = []
    dirr = Path(directory)
    folders = []
    for item in dirr.iterdir():
        if not item.is_dir():
            continue
        if item.name in blacklist:
            continue
        folders.append(str(item))
    return folders


def get_info(filename):
    i = 0
    stems = []
    others = []
    is_stem = False
    temp = ''
    while i < len(filename):
        if filename[i] == ']':
            is_stem = False
            stems.append(temp.strip())
            temp = ''
            i += 1
            continue
        if is_stem:
            temp += filename[i]
            i += 1
            continue
        if filename[i] == '[':
            is_stem = True
            i += 1
            if temp:
                others.append(temp.strip())
                temp = ''
            continue

        temp += filename[i]
        i += 1

    if temp:
        others.append(f'[{temp.strip()}')

    return stems, others


def parse_filename(filename: str) -> dict:
    """Split an anime file name into fansub group, episode, resolution and tags.

    ``[Airota&VCB-Studio] Title [01][Hi10p_1080p][x264_2flac]`` becomes
    group ``Airota&VCB-Studio``, episode ``01``, resolution ``Hi10p_1080p``.
    """
    stems, others = get_info(Path(filename).stem)

    stems = list(stems)
    group = ''
    if stems:
        first = stems[0]
        if not (_EPISODE_RE.match(first) or _SPECIAL_RE.match(first) or _RESOLUTION_RE.search(first)):
            group = stems.pop(0)

    episode = ''
    resolution = ''
    tags = []
    for stem in stems:
        stem = stem.strip()
        if not stem:
            continue
        if not episode and (_EPISODE_RE.match(stem) or _SPECIAL_RE.match(stem)):
            episode = stem
            continue
        if not resolution and _RESOLUTION_RE.search(stem):
            resolution = stem
            continue
        tags.append(stem)

    title = ' '.join(others).strip()

    # Many releases keep the episode number outside the bracket tags:
    # ``[Group] Title - 05 [1080p].mkv``.
    if not episode:
        match = re.search(r'第\s*(\d{1,4})\s*[话話集]', title)
        if match:
            episode = match.group(1)
        else:
            match = re.search(r'(?:^|[\s\-–—~_])(\d{1,4})(?:\s*v\d)?(?=[\s.]|$)', title)
            if match:
                episode = match.group(1)
    if not resolution:
        match = _RESOLUTION_RE.search(title)
        if match:
            resolution = match.group(0).strip()

    return {
        'group': group or '未知',
        'episode': episode,
        'resolution': resolution,
        'tags': tags,
        'title': title,
    }


def episode_sort_key(episode: str):
    match = re.match(r'(\d+)', episode or '')
    if match:
        return 0, int(match.group(1)), episode
    return 1, 0, episode or ''


def scan_files(directory, suffixes=None) -> list[dict]:
    """List the video files of a folder with their parsed name information."""
    suffix_set = VIDEO_SUFFIXES if suffixes is None else {i.lower() for i in suffixes}
    folder = Path(directory)
    if not folder.is_dir():
        return []

    files = []
    for path in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
        if not path.is_file() or path.suffix.lower() not in suffix_set:
            continue
        try:
            stat = path.stat()
        except OSError:
            continue
        files.append({
            'name': path.name,
            'path': str(path),
            'size': stat.st_size,
            'mtime': stat.st_mtime,
            'suffix': path.suffix.lower(),
            **parse_filename(path.name),
        })
    return files


if __name__ == '__main__':
    print(parse_filename('[Airota&VCB-Studio] Saenai Heroine no Sodatekata [01][Hi10p_1080p][x264_2flac].mkv'))
