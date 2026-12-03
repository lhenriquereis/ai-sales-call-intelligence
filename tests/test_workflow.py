import unittest
from src.core import Workflow, extract, validate_proposal, FIELDS
from src.samples import CASES, INITIAL

FULL = CASES['Discovery — six signals']
PARTIAL = CASES['Follow-up — partial information']
NONE = CASES['No explicit evidence']

class ExtractionTests(unittest.TestCase):
    def test_full(self): self.assertEqual(set(extract(FULL)), set(FIELDS))
    def test_partial(self): self.assertEqual(set(extract(PARTIAL)), {'objections','decision_timeline','next_steps'})
    def test_no_inference(self): self.assertEqual(extract(NONE), {})
    def test_conflicting_statements(self):
        self.assertEqual(extract('Customer: We plan to decide by May.\nCustomer: We plan to decide by June.'), {})
    def test_unknown_property(self):
        with self.assertRaises(ValueError): validate_proposal(FULL, {'deal_stage': {'value':'won','evidence':FULL}})
    def test_fabricated_evidence(self):
        with self.assertRaises(ValueError): validate_proposal(FULL, {'objections': {'value':'X','evidence':'Customer: X'}})
    def test_rep_evidence(self):
        with self.assertRaises(ValueError): validate_proposal(NONE, {'qualification_details': {'value':'100000','evidence':'Sales rep: I think your budget may be BRL 100000.'}})
    def test_partial_evidence_rejected(self):
        with self.assertRaises(ValueError): validate_proposal(FULL, {'objections': {'value':'timeline','evidence':'Customer: Our main concern is the implementation'}})
    def test_empty_transcript(self):
        with self.assertRaises(ValueError): extract(' ')

class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.w=Workflow(); self.w.seed_deal('D1', INITIAL)
    def tearDown(self): self.w.close()
    def ingest(self, cid='C1', transcript=FULL): return self.w.ingest(cid,'D1',transcript)
    def test_pending_does_not_write(self):
        self.assertEqual(self.ingest()['status'],'PENDING_REVIEW');self.assertEqual(self.w.deal('D1')['data'],INITIAL)
    def test_approve(self):
        self.ingest();self.w.review('C1','rep','approve'); self.assertEqual(len(self.w.deal('D1')['data']),6); self.assertEqual(self.w.call('C1')['status'],'APPLIED')
    def test_reject(self):
        self.ingest();self.w.review('C1','rep','reject');self.assertEqual(self.w.deal('D1')['data'],INITIAL);self.assertEqual(self.w.call('C1')['status'],'REJECTED')
    def test_partial_preserves_other_fields(self):
        self.ingest();self.w.review('C1','rep','approve',{'competitors':'Example CRM'});self.assertEqual(self.w.deal('D1')['data'],INITIAL|{'competitors':'Example CRM'})
    def test_duplicate_ingestion(self):
        self.ingest();self.ingest();self.assertEqual(len(self.w.audit()),2)
    def test_conflicting_call_id(self):
        self.ingest();
        with self.assertRaises(ValueError):self.ingest(transcript=PARTIAL)
    def test_double_approval(self):
        self.ingest();self.w.review('C1','rep','approve')
        with self.assertRaises(ValueError):self.w.review('C1','rep','approve')
        self.assertEqual(self.w.deal('D1')['version'],1)
    def test_stale_review(self):
        self.ingest();self.ingest('C2',PARTIAL);self.w.review('C2','rep','approve');before=self.w.deal('D1')
        with self.assertRaises(ValueError):self.w.review('C1','rep','approve')
        self.assertEqual(self.w.deal('D1'),before)
    def test_correction_requires_reason(self):
        self.ingest()
        with self.assertRaises(ValueError):self.w.review('C1','rep','approve',{'competitors':'Other'})
        self.assertEqual(self.w.call('C1')['status'],'PENDING_REVIEW')
    def test_corrected_review_audited(self):
        self.ingest();self.w.review('C1','rep','approve',{'competitors':'Example CRM (vendor)'},'Normalized vendor label')
        self.assertEqual(self.w.audit()[-1]['detail']['reason'],'Normalized vendor label')
        self.assertEqual(self.w.deal('D1')['data']['competitors'],'Example CRM (vendor)')
    def test_unsuggested_field_rejected(self):
        self.ingest(transcript=PARTIAL)
        with self.assertRaises(ValueError):self.w.review('C1','rep','approve',{'competitors':'X'})
        self.assertEqual(self.w.deal('D1')['version'],0)
    def test_no_suggestions(self):
        self.assertEqual(self.ingest(transcript=NONE)['status'],'NO_SUGGESTIONS')
        with self.assertRaises(ValueError):self.w.review('C1','rep','approve')
    def test_empty_selection(self):
        self.ingest()
        with self.assertRaises(ValueError):self.w.review('C1','rep','approve',{})
    def test_supplied_payload(self):
        payload={'competitors': {'value':'Example CRM','evidence':'Customer: We are also evaluating Example CRM.'}}
        self.w.ingest('C1','D1',FULL,payload)
        self.assertEqual(self.w.audit()[-1]['detail']['source'],'provided_payload')
        self.w.review('C1','rep','approve')
        self.assertEqual(self.w.deal('D1')['data']['competitors'],'Example CRM')
    def test_unknown_deal(self):
        with self.assertRaises(ValueError):self.w.ingest('C1','unknown',FULL)

if __name__=='__main__':unittest.main()
