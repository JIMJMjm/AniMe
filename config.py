import json


def read_json(filename):
    with open(filename, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data


def save_json(data, filename):
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


en_US = {'TAB_downloader': 'Downloader',
         'TAB_subtracker': 'Subtracker',
         'TAB_bank': 'Bank',
         'dl_label_search': 'Search:',
         'dl_label_download': 'Copy Link',
         'dl_label_releaser': 'Releaser:',
         'dl_label_kw': 'Keywords:',
         'dl_label_group': 'Group id:',
         'dl_label_st': 'Sort id:',
         'dl_label_result': 'Results:',
         'dl_button_search': 'Search',
         'bank_add_entry': '+ Entry',}
