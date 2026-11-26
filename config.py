from dataclasses import dataclass, asdict
from json import JSONEncoder, dump as jsondump, load as jsonload


@dataclass
class SubjectInfo:
    id: int
    name: dict
    nickname: list
    date: str
    weekday:str
    platform: str
    thumb: str
    desc: str
    staff: dict
    tags: list
    score: float
    rating: dict
    collection: dict
    subentry: int
    episode: int

    def to_dict(self):
        return asdict(self)


@dataclass
class SingleEpisodeInfo:
    date: str
    name: dict
    length: str
    desc: str
    index: int

    def to_dict(self):
        return asdict(self)


@dataclass
class SingleLinkInfo:
    id: int
    name: dict
    thumb: str
    definition: str

    def to_dict(self):
        return asdict(self)


class AIOEncoder(JSONEncoder):
    def default(self, o):
        if isinstance(o, SubjectInfo) or isinstance(o, SingleEpisodeInfo) or isinstance(o, SingleLinkInfo):
            return o.to_dict()
        super().default(o=o)
        return ''


def read_json(filename):
    with open(filename, 'r', encoding='utf-8') as f:
        data = jsonload(f)
    return data


def save_json(data, filename):
    with open(filename, 'w', encoding='utf-8') as f:
        jsondump(data, f, cls=AIOEncoder, ensure_ascii=False, indent=2)


en_US = {'TAB_retriever': 'Retriever',
         'TAB_subtracker': 'Subtracker',
         'TAB_bank': 'Bank',
         'dl_label_kw': 'Keywords:',
         'dl_label_group': 'Group id:',
         'dl_label_st': 'Sort id:',
         'dl_label_releaser': 'Releaser:',
         'dl_label_result': 'Results:',
         'dl_placeholder_kw': 'Type keywords and press Enter to search',
         'dl_placeholder_groups': 'All groups',
         'dl_placeholder_sorts': 'All sorts',
         'dl_button_search': 'Search',
         'dl_button_download': 'Download',
         'dl_summary': '{total} entries  ·  {selected} selected',
         'dl_hint': 'Click a result to select it; hold and drag to select several.',
         'dl_tip_download': 'Open every checked result in your downloader.',
         'dl_no_selection': 'No result selected.',
         'dl_downloading': 'Opened {count} selected link(s) in the downloader.',
         'dl_download_failed': 'Could not open the selected link(s).',
         'bank_add_entry': '+ Entry'}
