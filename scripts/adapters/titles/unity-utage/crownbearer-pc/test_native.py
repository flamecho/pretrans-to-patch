import unittest
from display_fields import extract


class NativeTests(unittest.TestCase):
    def test_display_identity_and_unknown_surfaces(self):
        chapter = {'settingList': [
            {'name': 'book:SelectTbl{}', 'rows': [
                {'strings': ['id', 'text', 'hint']},
                {'rowIndex': 3, 'strings': ['route_key', '$(Name)の選択', '補足'], 'isEmpty': False},
                {'rowIndex': 4, 'strings': ['hidden_key', '秘密', ''], 'isCommentOut': True}]},
            {'name': 'book:Unreviewed', 'rows': [{'strings': ['id', 'caption']},
                {'rowIndex': 3, 'strings': ['key', '未確認']}]}
        ]}
        result = extract(chapter)
        self.assertEqual([f['source'] for f in result['fields']], ['$(Name)の選択', '補足'])
        self.assertEqual(result['fields'][0]['resource_key'], 'route_key')
        self.assertEqual(result['fields'][0]['source_grid'], 'book:SelectTbl{}')
        self.assertEqual(result['fields'][0]['grid_ordinal'], 0)
        self.assertEqual(result['unprofiled_sheets'][0]['sheet'], 'Unreviewed')
        self.assertEqual(result['unprofiled_sheets'][0]['source_grid'], 'book:Unreviewed')

    def test_bad_shape_and_special_marker(self):
        with self.assertRaises(ValueError):
            extract({'other': []})
        result = extract({'settingList': [{'name': 'Localize', 'rows': [
            {'strings': ['id', 'Japanese']}, {'rowIndex': 1, 'strings': ['x', '●special']}]}]})
        self.assertFalse(result['fields'])
        self.assertEqual(len(result['skipped_special_fields']), 1)
        self.assertEqual(result['skipped_special_fields'][0]['source_grid'], 'Localize')

    def test_same_suffix_and_duplicate_names_remain_distinct(self):
        chapter = {'settingList': [
            {'name': name, 'rows': [{'strings':['id','Japanese']},
             {'rowIndex':1,'strings':['same_key',text]}]}
            for name,text in [('A:Localize','A'),('B:Localize','B'),('B:Localize','C')]
        ]}
        fields = extract(chapter)['fields']
        self.assertEqual([f['grid_ordinal'] for f in fields], [0,1,2])
        self.assertEqual([f['source_grid'] for f in fields], ['A:Localize','B:Localize','B:Localize'])
        self.assertEqual(len({(f['grid_ordinal'],f['row_ordinal'],f['column']) for f in fields}), 3)


if __name__ == '__main__':
    unittest.main()
