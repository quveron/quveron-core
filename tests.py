"""Run: python tests.py"""
import copy
import tempfile
import unittest

import chain as c
import node as n
import wallet as w

# Easy difficulty so tests run fast
c.START_TARGET = c.EASIEST_TARGET = 2**256 // 8


class Rules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pk, cls.sk = w.ML_DSA_65.keygen()
        cls.me = w.address_from_public_key(cls.pk)
        cls.friend = w.address_from_public_key(w.ML_DSA_65.keygen()[0])
        cls.chain = [c.GENESIS]
        cls.chain.append(c.mine_block(cls.chain, [], cls.me))
        tx = {"public_key": cls.pk.hex(), "to": cls.friend, "amount": c.COIN // 2,
              "fee": c.FEE, "nonce": 0}
        tx["signature"] = w.ML_DSA_65.sign(cls.sk, c.signing_message(tx)).hex()
        cls.tx = tx
        cls.chain.append(c.mine_block(cls.chain, [tx], cls.me))

    def rejected(self, change):
        bad = copy.deepcopy(self.chain)
        change(bad)
        with self.assertRaises(ValueError):
            c.replay(bad)

    def test_balances(self):
        balances, _ = c.replay(self.chain)
        self.assertEqual(balances[self.friend], c.COIN // 2)
        self.assertEqual(balances[self.me], 2 * c.REWARDS[0] - c.COIN // 2)

    def test_genesis_is_fixed(self):
        self.rejected(lambda b: b[0].update(message="other"))

    def test_tampered_amount(self):
        self.rejected(lambda b: b[2]["transactions"][0].update(amount=1))

    def test_bad_miner_address(self):
        self.rejected(lambda b: b[1].update(miner="qvo1abc"))
        with self.assertRaises(ValueError):
            c.mine_block(self.chain, [], "qvo1abc")

    def test_too_many_transactions(self):
        self.rejected(lambda b: b[2].update(transactions=[self.tx] * 101))

    def test_future_block(self):
        self.rejected(lambda b: b[2].update(timestamp=c.now_ms() + 10**7))

    def test_replayed_transaction_skipped(self):
        block = c.mine_block(self.chain, [self.tx], self.me)
        self.assertEqual(block["transactions"], [])

    def test_supply_cap(self):
        total = sum(r * c.BLOCKS_PER_PERIOD for r in c.REWARDS)
        self.assertLessEqual(total, 16_800_000 * c.COIN)
        self.assertEqual(c.block_reward(10 * c.BLOCKS_PER_PERIOD + 1), 0)

    def test_node_prefers_more_work(self):
        with tempfile.TemporaryDirectory() as folder:
            node = n.Node(folder)
            self.assertTrue(node.adopt(self.chain))
            self.assertFalse(node.adopt(self.chain[:2]))
            self.assertEqual(len(node.chain), 3)


if __name__ == "__main__":
    unittest.main()
