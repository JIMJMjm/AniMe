from config import read_json

bank = read_json('bank.json')


def refresh_from_bank():
    global bank
    bank = read_json('bank.json')


def add_to_bank(item):
    for y, i in enumerate(bank):
        if item == i:
            return
        if item[0] == i[0]:
            bank[y] = i
            return

    bank.append(item)


def get_item_from_bank(item_id):
    for i in bank:
        if i[0] == item_id:
            return i
    else:
        print('Item not found.')
        return None
