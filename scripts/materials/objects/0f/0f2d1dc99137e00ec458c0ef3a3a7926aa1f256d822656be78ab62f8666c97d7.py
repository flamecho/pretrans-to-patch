"""Synthetic AVM2 boundary/index regressions; contains no game data."""
import unittest
import air_abc as A

class ABCBoundaries(unittest.TestCase):

    def test_s32_is_var_u32_twos_complement_not_sleb(self):
        self.assertEqual(A.s32v(bytes([100]), 0), (100, 1))
        self.assertEqual(A.s32v(bytes([255, 255, 255, 255, 15]), 0), (-1, 5))

    def test_string_indices_reserve_zero(self):
        abc = object.__new__(A.ABC)
        abc.strs = ['first', 'last']
        self.assertEqual(abc.s(0), '')
        self.assertEqual(abc.s(1), 'first')
        self.assertEqual(abc.s(2), 'last')
        self.assertEqual(abc.s(3), '?3')

    def test_metadata_advances_into_following_trait(self):
        abc = object.__new__(A.ABC)
        abc.d = bytes([1, 65, 0, 2, 2, 1, 128, 1, 2, 0, 1, 0, 0])
        traits, end = abc._traits(0, 2)
        self.assertEqual(end, len(abc.d))
        self.assertEqual(traits[0][2]['meta'], [1, 128])
        self.assertEqual(traits[1], (2, 0, {'slot': 1, 'type': 0}))

    def test_lookupswitch_targets_relative_to_opcode(self):
        abc = object.__new__(A.ABC)
        code = bytes([2, 27, 8, 0, 0, 0, 255, 255, 255])
        ins = A.disasm(abc, code)
        self.assertIn('default=@0009 cases=@0000', ins[1][1])
if __name__ == '__main__':
    unittest.main()
