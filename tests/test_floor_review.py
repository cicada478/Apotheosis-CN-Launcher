import json
import tempfile
import unittest
from pathlib import Path
from floor_review import index_run,match_choices


class ReviewTests(unittest.TestCase):
    def test_next_reward_has_previous_card_and_no_future_card(self):
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp)
            (d/'job.json').write_text('{}')
            a,b,c=[{'id':x} for x in 'ABC']
            def record(cards,deck):
                return json.dumps(dict(from_game=dict(game_state=dict(floor=0,screen_type='CARD_REWARD',
                    screen_state=dict(cards=cards),deck=deck))))
            (d/'messages.ndjson').write_text('\n'.join([record([b,c],[a])]*2+[record([a,c],[a,b])]))
            m=dict(card_choices=[dict(floor=0,picked='B',not_picked=['C']),dict(floor=0,picked='C',not_picked=['A'])])
            row=index_run(d)[0]
            self.assertEqual(len(row['offers']),2)
            result=match_choices(m,0,row)
            self.assertEqual(result[0][2]['deck'],[a])
            self.assertEqual(result[1][2]['deck'],[a,b])

    def test_skip_preserves_upgrades_without_snapshot(self):
        m=dict(card_choices=[dict(floor=5,picked='SKIP',not_picked=['Bash+1','Feed'])])
        picked,cards,state=match_choices(m,5,{})[0]
        self.assertEqual(cards[0]['key'],'Bash+1')
        self.assertIsNone(state)

class InventoryTests(unittest.TestCase):
    def test_shop_is_not_transform(self):
        from floor_review import changes
        keep=dict(id='A',uuid='1')
        first=dict(deck=[keep,dict(id='Strike_R',uuid='2')])
        last=dict(deck=[keep,dict(id='Bash',uuid='3')])
        self.assertEqual([k for k,a,b in changes(first,last,{},4)],['移除','新增'])
        data=dict(event_choices=[dict(floor=4,cards_transformed=['Strike_R'],cards_obtained=['Bash'])])
        self.assertEqual(changes(first,last,data,4),[('转化',first['deck'][1:],last['deck'][1:])])

    def test_upgrade_one_of_two(self):
        from floor_review import changes
        a,b=[dict(id='Bash',uuid=str(i)) for i in range(2)]
        plus=dict(b,upgrades=1)
        self.assertEqual(changes(dict(deck=[a,b]),dict(deck=[a,plus]),{},1),[('升级',[b],[plus])])

    def test_potion_slots_and_relics_are_time_specific(self):
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp)
            def log(potion,relic):
                g=dict(floor=1,deck=[dict(id='A')],potions=[dict(id=potion)],relics=[dict(id=relic)])
                return json.dumps(dict(from_game=dict(game_state=g)))
            (d/'messages.ndjson').write_text(log('Potion Slot','R')+'\n'+log('Block Potion','S'))
            row=index_run(d)[1]
            self.assertEqual(row['first']['potions'][0]['id'],'Potion Slot')
            self.assertEqual(row['last']['potions'][0]['id'],'Block Potion')
            self.assertEqual(row['first']['relics'][0]['id'],'R')
