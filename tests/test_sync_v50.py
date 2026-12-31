import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts import sync_facebook as sync, search
from scripts.listing_rules import is_sold_listing, stable_keys


class SyncTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.out = self.root / 'facebook.json'
        self.src = self.root / 'input.json'
        self.ad = dict(title='2015 Toyota Prius', category='prius_early', source='Facebook Marketplace',
                       distanceMi=100, price=4000, url='https://www.facebook.com/marketplace/item/111',
                       listingStatus='Available',sellerType='Private')

    def write(self, rows, **extras):
        self.src.write_text(json.dumps(dict(listings=rows, **extras)))
        with contextlib.redirect_stdout(io.StringIO()):
            sync.main(['sync',str(self.src),str(self.out)])
        return json.loads(self.out.read_text())

    def test_recheck_and_restore(self):
        result=self.write([self.ad])
        first=result['listings'][0]['firstSeenAt']
        result=self.write([])
        self.assertEqual((len(result['listings']),result['verifyCount'],result['soldCount']),(0,1,0))
        restored=self.write([dict(self.ad,price=3100,listingStatus='Pending')])
        self.assertEqual(restored['verifyCount'],0)
        car=restored['listings'][0]
        self.assertEqual((car['firstSeenAt'],car['previousPrice']),(first,4000))
        self.assertIsNone(car['postedAt'])

    def test_explicit_closed(self):
        for status in ('Removed','Out of stock','Ended','Closed'):
            self.assertTrue(is_sold_listing(dict(listingStatus=status)))
        result=self.write([self.ad,dict(self.ad,listingStatus='Sold')])
        self.assertEqual((result['soldCount'],len(result['listings'])),(1,0))
        self.assertEqual(self.write([self.ad])['soldCount'],1)

    def test_full_roundtrip(self):
        data=Path(__file__).resolve().parents[1]/'data'
        shutil.copy(data/'facebook.json',self.out)
        adjacent=self.root/'listings.json'
        shutil.copy(data/'listings.json',adjacent)
        old=json.loads(self.out.read_text())
        with contextlib.redirect_stdout(io.StringIO()):
            sync.main(['sync',str(data/'facebook.json'),str(self.out)])
        new=json.loads(self.out.read_text())
        self.assertEqual(adjacent.read_bytes(),(data/'listings.json').read_bytes())
        for name in ('soldListings','partsExcludedListings','verifyListings'):
            self.assertTrue({r['url'] for r in old[name]} <= {r['url'] for r in new[name]})
        self.assertEqual(new['partsExcludedCount'],old['partsExcludedCount'])
        self.assertEqual(new['hotDealAlerts']['replyCount'],old['hotDealAlerts']['replyCount'])
        self.assertEqual(len(new['listings'])+len(new['verifyListings']),len(old['listings'])+len(old['verifyListings']))

    def test_wrong_target_or_corrupt_output(self):
        self.out=self.root/'listings.json'
        with self.assertRaises(ValueError): self.write([])
        self.out=self.root/'facebook.json'
        self.out.write_text('broken')
        with self.assertRaises(ValueError): self.write([])
        self.assertEqual(self.out.read_text(),'broken')

    def test_preserve_sanitized_alerts_and_source(self):
        when='2026-12-20T00:00:00Z'
        self.write([dict(self.ad,sellerId='private')],sourceSync={'OfferUp':dict(status='checked',lastSuccessfulSync=when)},
                   hotDealAlerts={'items':[dict(self.ad,status='replied',replyText='secret',threadId='hidden')]})
        result=self.write([],sourceSync={'OfferUp':dict(status='blocked')})
        self.assertEqual(result['sourceSync']['OfferUp']['lastSuccessfulSync'],when)
        self.assertEqual(result['hotDealAlerts']['replyCount'],1)
        self.assertNotIn('secret',self.out.read_text())
        self.assertNotIn('sellerId',self.out.read_text())
        self.assertFalse(sync.sanitize_hot_deal_alerts({'items':[dict(url='https://example.com/inbox/a')]})['items'])

    def test_distance(self):
        for value in (800.01,-0.1):
            self.assertIsNone(sync.convert(dict(self.ad,distanceMi=value)))

    def test_identity(self):
        twin=dict(self.ad,url=self.ad['url']+'2')
        self.assertEqual(len(self.write([self.ad,twin])['listings']),2)
        self.assertFalse(stable_keys(dict(isAuction=True,source='IAA',lotNumber=88)) &
                         stable_keys(dict(isAuction=True,source='Copart',lotNumber=88)))

    def test_wrecked(self):
        for name in ['Lexus RX','BMW X5','Mercedes-Benz C300','Toyota Corolla Cross']:
            ad=dict(self.ad, title='2024 '+name,description='engine problem',city='Atlanta',state='GA')
            self.assertEqual(search.classify(ad)['category'],'luxury-wrecked')
            self.assertIsNone(search.classify(dict(ad,description='No damage')))
            self.assertIsNone(search.classify(dict(ad,title='2021 '+name)))

    def test_spelling_variants(self):
        for model in ("PrUis", "Pirus", "PrIous", "Piruis"):
            original = "2013 Toyota " + model
            row = search.classify(dict(self.ad, title=original, city="Atlanta", state="GA", description="no arranca"))
            self.assertEqual(row["category"],"prius-2010-2016")
            self.assertEqual(row["title"],original)
        self.assertIsNone(search.classify(dict(self.ad,title="2014 Honda Accord", description="trade for pruis",city="Atlanta",state="GA")))

    def test_stop_first_failure(self):
        with patch.object(search,'_offerup_query',return_value=([],False)) as f:
            self.assertEqual(search.search_offerup().coverage(0)['status'],'blocked')
            f.assert_called_once()
