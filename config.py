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

# Display name of the information source.
SOURCE_ALIAS = 'bgm.tv'

bank_cn = {
    'search': '搜索标题、别名、标签、字幕组…',
    'sort_label': '排序',
    'platform_label': '平台',
    'status_label': '状态',
    'all': '全部',
    'with_local': '有本地文件',
    'without_local': '无本地文件',
    'unfinished': '未看完',
    'finished': '已看完',
    'sort_title': '标题 A→Z',
    'sort_score': '评分 高→低',
    'sort_progress': '进度 多→少',
    'sort_date': '播出日期 新→旧',
    'sort_added': '添加时间 新→旧',
    'sort_number': '编号 小→大',
    'new': '新建',
    'new_local': '从本地新建',
    'new_number': '从编号新建',
    'refresh': '刷新',
    'refreshed': '动画库已刷新。',
    'syncing': '正在从 {source} 同步《{title}》…',
    'synced': '已同步：{title}',
    'sync_failed': '同步失败：{error}',
    'back': '← 返回',
    'home': '动画库',
    'count': '{count} 部动画',
    'empty': '动画库还是空的，点击“新建”添加词条。',
    'importing': '正在从 {folder} 导入…',
    'import_done': '已导入 {count} 个 amz 文件。',
    'import_none': '所选文件夹中没有找到 .amz 文件。',
    'import_errors': '有 {count} 个文件未能导入：\n{detail}',
    'creating': '正在从 {source} 获取 #{number} 的信息…',
    'created': '已新建：{title}',
    'create_failed': '新建失败：{error}',
    'number_prompt': '请输入 {source} 的统一编号：',
    'number_title': '从编号新建',
    'invalid_number': '编号必须是数字。',
    'local': '本地文件',
    'detail': '详细信息',
    'no_local': '该词条还没有关联本地文件夹，现在选择吗？',
    'choose_local': '选择本地文件夹',
    'local_missing': '本地文件夹不存在：{path}',
    'progress': '进度',
    'not_rated': '未评分',
    'my_rating': '我的评分',
    'score': '{score:.1f} 分 · {count} 人评分',
    'episodes': '正片',
    'opening': '片头曲',
    'ending': '片尾曲',
    'special': '特别篇',
    'else': '其他',
    'detail_title': '动画详细信息',
    'related': '关联作品',
    'tags': '标签',
    'staff': '制作信息',
    'no_episodes': '没有剧集信息',
    'watched': '已看',
    'unwatched': '未看',
    'local_title': '{title} - 本地文件',
    'local_open': '打开文件夹',
    'local_refresh': '刷新',
    'local_sort': '排序',
    'local_order': '顺序',
    'local_group': '分组',
    'local_fansub': '字幕组',
    'local_all_fansubs': '全部字幕组',
    'local_no_files': '该文件夹中没有找到视频文件。',
    'local_file_count': '{count} 个视频文件',
    'sort_name': '文件名',
    'sort_episode': '集数',
    'sort_size': '大小',
    'sort_mtime': '修改时间',
    'sort_group': '字幕组',
    'group_group': '按字幕组',
    'group_resolution': '按分辨率',
    'group_none': '不分组',
    'unknown': '未知',
    'col_file': '文件',
    'col_episode': '集数',
    'col_group': '字幕组',
    'col_resolution': '分辨率',
    'col_tags': '标签',
    'col_size': '大小',
    'col_mtime': '修改时间',
}

