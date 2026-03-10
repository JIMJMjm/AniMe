import json
from xml.etree import ElementTree as ET

import requests as rq

TOKENS = {
    'AniMe_Dev_0.1.0': 'O4Lue7jSHf0tw5uT2kZcBdYrCmcXhuVd5IXpcqcM'
}
HEADER = {
    'Authorization': 'Bearer ' + TOKENS['AniMe_Dev_0.1.0'],
    'User-Agent': 'JIM_JMJm/AniMe/0.1.0'
}
HEADER1 = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
                         'Chrome/138.0.0.0 Safari/537.36'}


def get_subject(subject_id):
    r1 = rq.get(f'https://api.bgm.tv/v0/subjects/{subject_id}', headers=HEADER)
    return json.loads(r1.text)


def get_subject_episodes(subject_id):
    r1 = rq.get(f'https://api.bgm.tv/v0/episodes?subject_id={subject_id}', headers=HEADER)
    return json.loads(r1.text)


def get_subject_links(subject_id):
    r1 = rq.get(f'https://api.bgm.tv/v0/subjects/{subject_id}/subjects', headers=HEADER)
    return json.loads(r1.text)


def get_picture_bgm(url):
    r1 = rq.get(url, headers=HEADER)
    return r1.content


def search_for_torrent(kw, sort_id, group_id):
    r1 = rq.get('https://dmhy.11111118.xyz/topics/rss/rss.xml?'
                f'keyword={kw}&sort_id={sort_id}&team_id={group_id}',
                headers=HEADER1)
    etree = ET.fromstring(r1.content)
    items = etree.findall('.//item')
    items = items[:100]
    parsed_items = [{
        'title': item.find('title').text,
        'author': item.find('author').text,
        'category': item.find('category').text,
        'url': item.find('enclosure').attrib['url']
    } for item in items]
    return parsed_items


class Parser:
    def __init__(self, data, parser_type):
        self.data = data
        self.parser_type = parser_type

    def parse_subject(self):
        data = self.data
        infobox1 = data['infobox']
        infobox2 = infobox1.copy()
        weekday = 'Unknown'
        for i in infobox1:  # Aquire Weekday
            if i['key'] == '放送星期':
                weekday = i['value']
                infobox2.remove(i)
            if i['key'] == '中文名' or i['key'] == '话数' or i['key'] == '放送开始' or i['key'] == '播放结束':
                infobox2.remove(i)

        parsed_data = \
            {
                'subject_id': data['id'],
                'date': data['date'],
                'weekday': weekday,
                'platform': data['platform'],
                'thumb': data['images']['medium'],
                'description': data['summary'],
                'staff': {i['key']: i['value'] for i in infobox2},
                'name': {'ori': data['name'],
                         'cn': data['name_cn']},
                'tags': [(i['name'], i['count']) for i in data['tags']],
                'score': data['rating']['score'],
                'ratings': data['rating']['count'],
                'collection': data['collection'],
                'sub_entry': data['total_episodes'],
                'episodes': data['eps']
            }
        return parsed_data

    def parse_episodes(self):
        data = self.data['data']
        parsed_data = \
            {'main': [{'date': i['airdate'],
                       'name': {'ori': i['name'],
                                'cn': i['name_cn']},
                       'length': i['duration'],
                       'description': i['desc'],
                       'ep_index': i['ep']} for i in data if i['type'] == 0],
             'opening': [{'date': i['airdate'],
                          'name': {'ori': i['name'],
                                   'cn': i['name_cn']},
                          'length': i['duration'],
                          'description': i['desc'],
                          'ep_index': i['ep']} for i in data if i['type'] == 2],
             'ending': [{'date': i['airdate'],
                         'name': {'ori': i['name'],
                                  'cn': i['name_cn']},
                         'length': i['duration'],
                         'description': i['desc'],
                         'ep_index': i['ep']} for i in data if i['type'] == 3],
             'special': [{'date': i['airdate'],
                          'name': {'ori': i['name'],
                                   'cn': i['name_cn']},
                          'length': i['duration'],
                          'description': i['desc'],
                          'ep_index': i['ep']} for i in data if i['type'] == 1],
             'else': [{'date': i['airdate'],
                       'name': {'ori': i['name'],
                                'cn': i['name_cn']},
                       'length': i['duration'],
                       'description': i['desc'],
                       'ep_index': i['ep']} for i in data if i['type'] > 3]}
        return parsed_data

    def parse_links(self):
        data = self.data
        parsed_data = \
            [
                {
                    'name': {'ori': i['name'],
                             'cn': i['name_cn']},
                    'thumb': i['images']['medium'],
                    'relation': i['relation'],
                    'subject_id': i['id']
                } for i in data if i['type'] == 2
            ]
        return parsed_data

    def __call__(self):
        parser_type = self.parser_type
        if parser_type == 'subject':
            return self.parse_subject()
        elif parser_type == 'episodes':
            return self.parse_episodes()
        elif parser_type == 'links':
            return self.parse_links()
        return None


def allInfoOf(subject_id: int):
    """

    :param subject_id: Subject ID.
    :return: Subject info, subject episode info and subject links info in order.
    """
    return (Parser(get_subject(subject_id), parser_type='subject')(),
            Parser(get_subject_episodes(subject_id), parser_type='episodes')(),
            Parser(get_subject_links(subject_id), parser_type='links')())


def activate2():
    r1 = rq.get('https://api.bgm.tv/v0/subjects/345824', headers=HEADER)
    js = json.loads(r1.text)
    with open('test6.json', 'w', encoding='utf-8') as f:
        json.dump(js, f, ensure_ascii=False, indent=4)


def activate3():
    dic = {}
    for num in range(1, 100):
        r1 = rq.get(f'https://dmhy.11111118.xyz/topics/rss/rss.xml?sort_id={num}', headers=HEADER1)
        for i in r1.text.splitlines():
            if i.startswith('<title>'):
                if i[16:-19]:
                    dic[num] = i[16:-19]
                    print(num, dic[num], sep=' ')
                break
        with open(f'test3.json', 'w', encoding='utf-8') as f:
            json.dump(dic, f, ensure_ascii=False, indent=4)


def activate4():
    search_for_torrent('', '', '')


def activate5():
    with open('test3.json', 'r', encoding='utf-8') as f:
        dic = json.load(f)
    dicc = {dic[i]: i for i in dic}
    with open('sorts.json', 'w', encoding='utf-8') as f:
        json.dump(dicc, f, ensure_ascii=False, indent=2)


def activate6():
    js = allInfoOf(400602)
    with open('test7.json', 'w', encoding='utf-8') as f:
        json.dump(js, f, ensure_ascii=False, indent=4)


if __name__ == '__main__':
    activate6()
