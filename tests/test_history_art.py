import unittest
from history_art import Art


class ArtDetailTests(unittest.TestCase):
    def setUp(self):
        self.art=Art.__new__(Art)
        self.art.portrait=lambda *a: None
        self.art.cards={'Bash':dict(DESCRIPTION='!D! NL !M!',NAME='痛击')}
        self.art.relics={'Burning Blood':dict(DESCRIPTIONS=['回复 #b',' 点生命。'])}
        self.art.monsters={}

    def test_upgrade_and_relic(self):
        c=dict(id='Bash',name='痛击',cost=2)
        self.assertEqual(self.art.card(c)[2],'8\n2')
        self.assertEqual(self.art.card(dict(c,name='痛击+'))[2],'10\n3')
        self.assertEqual(self.art.relic(dict(name='燃烧之血',id='Burning Blood'),None)[1],'回复 6 点生命。')

    def test_route_alignment(self):
        m=dict(current_hp_per_floor=[70],gold_per_floor=[120],
               damage_taken=[dict(floor=1,damage=4,turns=2,enemies='Cultist')],
               card_choices=[dict(floor=1,picked='Bash')])
        tip=self.art.floor(m,0,'战斗',None)
        self.assertIn('生命 70',tip[1])
        self.assertIn('邪教徒',tip[2])
        self.assertIn('痛击',tip[2])
        self.assertEqual(self.art.floor(m,1,'结算',None)[1:3],('',''))
