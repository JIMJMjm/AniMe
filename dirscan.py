from pathlib import Path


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


if __name__ == '__main__':
    print(get_info('[Airota&VCB-Studio] Saenai Heroine no Sodatekata [01][Hi10p_1080p][x264_2flac]'))
