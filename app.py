import json
from pathlib import Path
import streamlit as st
from src.core import Workflow, FIELDS
from src.samples import CASES, INITIAL

st.set_page_config(page_title='AI Sales Call Intelligence', page_icon='🎧', layout='wide')
st.title('AI Sales Call Intelligence')
st.caption('RevOps portfolio • Gong → Claude → Slack → HubSpot')
st.info('Interactive simulation. All integrations are mocked; extraction uses deterministic offline rules or a manually supplied model response. No Claude API call is made. Use fictional data only. Nothing is sent to external services.')
if 'workflow' not in st.session_state:
    st.session_state.workflow = Workflow()
    st.session_state.workflow.seed_deal('DEMO-001', INITIAL)
    st.session_state.counter = 1
    st.session_state.active = None
w = st.session_state.workflow
with st.sidebar:
    st.header('Demo controls')
    case = st.selectbox('Fictional call', list(CASES))
    if st.button('Reset demo'):
        w.close()
        for k in ('workflow','counter','active', *(k for k in st.session_state.keys() if k.startswith(('CALL-', 'transcript_', 'review_')))):
            st.session_state.pop(k, None)
        st.rerun()
    st.caption('Data is temporary, isolated to this browser session. Reviewer identity is simulated.')
    st.markdown('**Pipeline**\n1. Gong transcript\n2. Structured extraction\n3. Slack review\n4. HubSpot update')
deal = w.deal('DEMO-001')
a,b,c = st.columns(3)
a.metric('CRM version', deal['version']); b.metric('CRM populated fields', len(deal['data'])); c.metric('Approved calls', sum(e['action']=='APPROVED_AND_APPLIED' for e in w.audit()))
left,right = st.columns([1,1])
with left:
    st.subheader('01 · Gong — call transcript')
    transcript = st.text_area('Synthetic transcript', CASES[case], height=260, key='transcript_'+case)
    mode = st.radio('Extraction mode', ['Offline rules (default)', 'Paste model JSON'], horizontal=True)
    payload = None
    if mode == 'Paste model JSON':
        with st.expander('Prompt for Claude or another LLM'):
            prompt = Path(__file__).with_name('docs').joinpath('integration-design.md').read_text(encoding='utf-8').split('## Claude structured extraction prompt')[1].split('The Python workflow')[0].strip()
            st.code(prompt + '\n\nTRANSCRIPT (fictional data):\n' + transcript, language='text')
        payload = st.text_area('Paste JSON response (no Markdown fences)', height=130)
    if st.button('Process completed call', type='primary'):
        call_id = f'CALL-{st.session_state.counter:03d}'
        try:
            proposal = json.loads(payload) if mode == 'Paste model JSON' else None
            if mode == 'Paste model JSON' and not isinstance(proposal, dict):
                raise ValueError('Model response must be a JSON object.')
            w.ingest(call_id,'DEMO-001',transcript,proposal)
            st.session_state.active=call_id
            st.session_state.counter+=1
            st.rerun()
        except ValueError as e:
            st.error(str(e))
    st.subheader('04 · HubSpot — simulated deal')
    st.table([{'Property':label,'Current value':deal['data'].get(key,'—')} for key,label in FIELDS.items()])
with right:
    st.subheader('02 · Claude — simulated extraction')
    if not st.session_state.active:
        st.caption('Process a completed call to generate a review.')
    else:
        call = w.call(st.session_state.active)
        st.caption(call['id']+' · '+call['status'])
        if not call['proposal']:
            st.warning('No explicit supported customer statements. CRM remains unchanged.')
        for k,v in call['proposal'].items():
            with st.expander(FIELDS[k]+': '+v['value'], expanded=False):
                st.write('Evidence: '+v['evidence'])
                st.write('CRM before extraction: '+call['base_data'].get(k,'—'))
        st.subheader('03 · Slack — human review')
        if call['status']=='PENDING_REVIEW':
            with st.form('review_'+call['id']):
                st.caption('Choose fields to apply; correct only when supported. Corrections require a reason.')
                changes={}
                for k,v in call['proposal'].items():
                    selected=st.checkbox('Apply '+FIELDS[k],value=True,key=call['id']+k+'check')
                    edited=st.text_input(FIELDS[k],value=v['value'],key=call['id']+k+'text')
                    if selected: changes[k]=edited
                reason=st.text_area('Review reason (required for corrections)',max_chars=1000)
                x,y=st.columns(2)
                approve=x.form_submit_button('Approve & update CRM',type='primary')
                reject=y.form_submit_button('Reject proposal')
            if approve or reject:
                try:
                    w.review(call['id'],'demo-sales-rep','approve' if approve else 'reject',changes,reason)
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
        elif call['status']=='APPLIED': st.success('Approved and applied atomically to simulated CRM.')
        elif call['status']=='REJECTED': st.warning('Rejected; no CRM changes applied.')
st.subheader('Audit trail')
events=w.audit()
if events:
    st.dataframe([{'Call':e['call_id'],'Action':e['action'],'Actor':e['actor'],'UTC':e['at']} for e in reversed(events)],hide_index=True,use_container_width=True)
    st.download_button('Download audit JSON',json.dumps(events,indent=2,ensure_ascii=False),'demo-audit.json','application/json')
else: st.caption('No events yet.')
