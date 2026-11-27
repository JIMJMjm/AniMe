"""Local anime library.

One ``.amz`` file (JSON in disguise) describes one anime entry: its metadata
from the information source, the episode list, the linked local folder, the
watch progress, the user rating and the cover thumbnail.  The Bank page builds
its widgets from these files.
"""

import base64
import os
import re
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from config import read_json, save_json
from netwk import allInfoOf, get_picture_bgm

BANK_DIR = Path('bank')
AMZ_SUFFIX = '.amz'
AMZ_VERSION = 1


def ensure_bank_dir():
    BANK_DIR.mkdir(parents=True, exist_ok=True)


def _image_mime(data: bytes) -> str:
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'image/png'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return 'image/webp'
    if data[:6] in (b'GIF87a', b'GIF89a'):
        return 'image/gif'
    return 'image/jpeg'


def encode_data_uri(data: bytes) -> str:
    return f'data:{_image_mime(data)};base64,' + base64.b64encode(data).decode('ascii')


def thumb_bytes(thumb: str, base: Path | str | None = None) -> bytes | None:
    """Return the image bytes of an embedded data URI or a local thumbnail."""
    if not thumb:
        return None

    if thumb.startswith('data:'):
        try:
            return base64.b64decode(thumb.split(',', 1)[1])
        except (IndexError, ValueError):
            return None

    if thumb.startswith(('http://', 'https://')):
        return None

    path = Path(thumb)
    if not path.is_absolute() and base is not None:
        path = Path(base) / path
    try:
        if path.is_file():
            return path.read_bytes()
    except OSError:
        return None
    return None


def _safe_name(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*\s]+', '_', name).strip('._') or 'anime'


def _normalize_progress(value) -> list[int]:
    watched = set()
    for item in value or []:
        try:
            watched.add(int(item))
        except (TypeError, ValueError):
            continue
    return sorted(watched)


@dataclass
class AnimeEntry:
    path: Path | None = None
    number: str = ''
    subject: dict = field(default_factory=dict)
    episodes: dict = field(default_factory=dict)
    links: list = field(default_factory=list)
    local_path: str = ''
    progress: list[int] = field(default_factory=list)
    rating: float = 0.0
    added: float = 0.0
    thumb: str = ''
    thumb_url: str = ''

    @property
    def id(self):
        return self.subject.get('id')

    @property
    def name(self) -> dict:
        return self.subject.get('name') or {}

    @property
    def display_title(self) -> str:
        return self.name.get('cn') or self.name.get('ori') or '未命名'

    @property
    def original_title(self) -> str:
        return self.name.get('ori') or ''

    @property
    def nickname(self) -> list:
        return self.subject.get('nickname') or []

    @property
    def score(self) -> float:
        try:
            return float(self.subject.get('score') or 0)
        except (TypeError, ValueError):
            return 0.0

    @property
    def score_count(self) -> int:
        rating = self.subject.get('rating') or {}
        if not isinstance(rating, dict):
            return 0
        if 'total' in rating:
            try:
                return int(rating['total'])
            except (TypeError, ValueError):
                pass
        total = 0
        for value in rating.values():
            if isinstance(value, (int, float)):
                total += int(value)
        return total

    @property
    def platform(self) -> str:
        return self.subject.get('platform') or ''

    @property
    def air_date(self) -> str:
        return self.subject.get('date') or ''

    @property
    def total_episodes(self) -> int:
        main = self.episodes.get('main') or []
        if main:
            return len(main)
        try:
            return int(self.subject.get('episode') or 0)
        except (TypeError, ValueError):
            return 0

    @property
    def watched_count(self) -> int:
        total = self.total_episodes
        if not total:
            return len(self.progress)
        return len({i for i in self.progress if 1 <= i <= total})

    @property
    def progress_percent(self) -> int:
        total = self.total_episodes
        if not total:
            return 0
        return int(round(self.watched_count / total * 100))

    @property
    def has_local(self) -> bool:
        return bool(self.local_path) and Path(self.local_path).is_dir()

    @property
    def search_text(self) -> str:
        tags = ' '.join(str(i[0]) if isinstance(i, (list, tuple)) else str(i)
                        for i in (self.subject.get('tags') or []))
        parts = [self.display_title, self.original_title, ' '.join(self.nickname), self.platform, tags]
        return ' '.join(parts).lower()

    def to_dict(self) -> dict:
        return {
            'amz': AMZ_VERSION,
            'number': self.number,
            'subject': self.subject,
            'episodes': self.episodes,
            'links': self.links,
            'local_path': self.local_path,
            'progress': self.progress,
            'rating': self.rating,
            'added': self.added,
            'thumb': self.thumb,
            'thumb_url': self.thumb_url,
        }

    @classmethod
    def from_data(cls, data, path: Path | None = None) -> 'AnimeEntry':
        library = {}
        if isinstance(data, list):
            if len(data) < 3:
                raise ValueError('AMZ 数据缺少动画信息')
            subject, episodes, links = data[0], data[1], data[2]
        elif isinstance(data, dict) and 'subject' in data:
            subject = data.get('subject') or {}
            episodes = data.get('episodes') or {}
            links = data.get('links') or []
            library = data
        elif isinstance(data, dict) and 'id' in data and 'name' in data:
            subject, episodes, links = data, {}, []
        else:
            raise ValueError('无法识别的 AMZ 数据')

        if not isinstance(subject, dict) or not isinstance(episodes, dict):
            raise ValueError('AMZ 动画信息格式错误')
        if not isinstance(links, list):
            links = []

        try:
            rating = float(library.get('rating') or 0)
        except (TypeError, ValueError):
            rating = 0.0
        try:
            added = float(library.get('added') or 0)
        except (TypeError, ValueError):
            added = 0.0

        entry = cls(
            path=path,
            number=str(library.get('number') or subject.get('id') or ''),
            subject=subject,
            episodes=episodes,
            links=links,
            local_path=library.get('local_path') or '',
            progress=_normalize_progress(library.get('progress')),
            rating=rating,
            added=added,
            thumb=library.get('thumb') or '',
            thumb_url=library.get('thumb_url') or subject.get('thumb') or '',
        )
        if not entry.added:
            entry.added = time.time()
        return entry


def load_entry(path: Path | str) -> AnimeEntry:
    path = Path(path)
    entry = AnimeEntry.from_data(read_json(str(path)), path)
    if not entry.thumb:
        entry.thumb = ''
    if not entry.thumb_url:
        entry.thumb_url = entry.subject.get('thumb') or ''
    return entry


def save_entry(entry: AnimeEntry, path: Path | str | None = None) -> AnimeEntry:
    target = Path(path) if path is not None else entry.path
    if target is None:
        raise ValueError('AMZ 文件路径未指定')
    target.parent.mkdir(parents=True, exist_ok=True)

    handle, temporary = tempfile.mkstemp(prefix=target.stem + '.', suffix='.tmp', dir=target.parent)
    os.close(handle)
    temporary = Path(temporary)
    try:
        save_json(entry.to_dict(), str(temporary))
        os.replace(temporary, target)
    finally:
        if temporary.exists():
            try:
                temporary.unlink()
            except OSError:
                pass
    entry.path = target
    return entry


def load_library() -> list[AnimeEntry]:
    ensure_bank_dir()
    entries = []
    for path in sorted(BANK_DIR.glob(f'*{AMZ_SUFFIX}')):
        try:
            entries.append(load_entry(path))
        except Exception as error:
            print(f'[bank] 跳过 {path.name}: {error}')
    return entries


def create_from_number(number: str | int) -> AnimeEntry:
    """Fetch one anime by its unified number and write a new AMZ entry."""
    ensure_bank_dir()
    number = str(int(number))
    source_subject, source_episodes, source_links = allInfoOf(int(number))

    subject = source_subject.to_dict()
    episodes = {key: [episode.to_dict() for episode in value]
                for key, value in source_episodes.items()}
    links = [link.to_dict() for link in source_links]

    entry = AnimeEntry(
        number=number,
        subject=subject,
        episodes=episodes,
        links=links,
        added=time.time(),
        thumb_url=subject.get('thumb') or '',
    )

    target = BANK_DIR / f'{number}{AMZ_SUFFIX}'
    if target.exists():
        try:
            old = load_entry(target)
            entry.local_path = old.local_path
            entry.progress = old.progress
            entry.rating = old.rating
            entry.added = old.added
            entry.thumb = old.thumb
        except Exception as error:
            print(f'[bank] 旧词条读取失败: {error}')

    try:
        url = entry.thumb_url.replace('/r/800/', '/r/400/')
        image = get_picture_bgm(url)
        if image:
            entry.thumb = encode_data_uri(image)
    except Exception as error:
        print(f'[bank] 封面下载失败: {error}')

    save_entry(entry, target)
    return entry


def sync_entry(entry: AnimeEntry) -> AnimeEntry:
    """Refresh one entry's metadata from the information source."""
    number = entry.subject.get('id') or entry.number
    if not number:
        raise ValueError('该词条没有可用于同步的编号')

    source_subject, source_episodes, source_links = allInfoOf(int(number))
    entry.number = str(number)
    entry.subject = source_subject.to_dict()
    entry.episodes = {key: [episode.to_dict() for episode in value]
                      for key, value in source_episodes.items()}
    entry.links = [link.to_dict() for link in source_links]
    entry.thumb_url = entry.subject.get('thumb') or entry.thumb_url

    try:
        url = entry.thumb_url.replace('/r/800/', '/r/400/')
        image = get_picture_bgm(url)
        if image:
            entry.thumb = encode_data_uri(image)
    except Exception as error:
        print(f'[bank] 封面同步失败: {error}')

    save_entry(entry)
    return entry


def import_folder(folder: Path | str) -> tuple[list[AnimeEntry], list[str]]:
    """Import every ``*.amz`` found in a folder (and its sub-folders)."""
    folder = Path(folder)
    if not folder.is_dir():
        raise ValueError('所选文件夹不存在')
    ensure_bank_dir()

    sources = sorted({path for path in folder.rglob(f'*{AMZ_SUFFIX}') if path.is_file()})
    imported = []
    errors = []

    for source in sources:
        try:
            entry = load_entry(source)
        except Exception as error:
            errors.append(f'{source.name}: {error}')
            continue

        target = BANK_DIR / f'{entry.number or _safe_name(source.stem)}{AMZ_SUFFIX}'
        try:
            if target.exists() and target.resolve() != source.resolve():
                old = load_entry(target)
                if not entry.local_path:
                    entry.local_path = old.local_path
                if not entry.progress:
                    entry.progress = old.progress
                if not entry.rating:
                    entry.rating = old.rating
                if not entry.thumb:
                    entry.thumb = old.thumb
                if old.added:
                    entry.added = old.added

            if not entry.local_path and source.resolve().parent != BANK_DIR.resolve():
                entry.local_path = str(source.parent.resolve())

            if entry.thumb and not entry.thumb.startswith(('data:', 'http')):
                data = thumb_bytes(entry.thumb, source.parent)
                if data is not None:
                    entry.thumb = encode_data_uri(data)

            if target.resolve() != source.resolve():
                save_entry(entry, target)
            else:
                save_entry(entry)
            imported.append(entry)
        except Exception as error:
            errors.append(f'{source.name}: {error}')

    return imported, errors
