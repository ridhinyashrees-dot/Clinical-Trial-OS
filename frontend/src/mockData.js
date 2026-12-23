// Fictional demonstration data only. This does not describe live agent activity.
export const demoSnapshot = {
  mode: 'demo', updatedAt: '2026-12-17T09:42:00Z',
  overview: { agents: 4, active: 2, inactive: 1, failed: 0, trialRecords: 128 },
  agents: [
    { id: 'agent1', number: '01', name: 'Trial Discovery & Matching', short: 'Discovery', state: 'active', stage: 'Search & ranking available', records: '128 records', metric: '6 matches', last: 'Demo · 9:42 AM', error: null, icon: 'search', description: 'Finds and ranks trial records against a sample profile.', input: 'Fictional profile: adult, asthma, Bengaluru', output: '6 sample trial matches · ranking complete', color: 'blue' },
    { id: 'agent2', number: '02', name: 'Preliminary Eligibility Screening', short: 'Screening', state: 'active', stage: 'Screening available', records: null, metric: '2 met · 1 unknown', last: 'Demo · 9:39 AM', error: null, icon: 'scan', description: 'Evaluates supplied criteria and identifies missing information.', input: 'Sample profile + 3 fictional trial criteria', output: '2 met · 0 not met · 1 unknown · 2 missing fields', color: 'teal', counts: { met: 2, notMet: 0, unknown: 1, missing: 2 } },
    { id: 'agent3', number: '03', name: 'Patient Communication', short: 'Communication', state: 'inactive', stage: 'Conversation ready · no live session', records: null, metric: '3 questions', last: 'Demo · 9:36 AM', error: null, icon: 'message', description: 'Collects answers to screening questions for reassessment.', input: 'Sample question: Have you used an inhaler recently?', output: '2 fictional answers collected · 1 pending · handoff simulated', color: 'violet', questions: 3, responses: 2, pending: 1, handoff: 'Simulated only' },
    { id: 'agent4', number: '04', name: 'Follow-up & Coordination', short: 'Coordination', state: 'not-implemented', stage: 'NOT IMPLEMENTED', records: null, metric: 'Coming soon', last: '—', error: null, icon: 'calendar', description: 'Planned follow-up and coordination stage.', input: 'Unavailable', output: 'Unavailable', color: 'gray' },
  ],
  workflow: [
    { label: 'Agent 1', sub: 'Discovery', status: 'implemented' }, { label: 'Agent 2', sub: 'Screening', status: 'implemented' }, { label: 'Agent 3', sub: 'Communication', status: 'partial' }, { label: 'Agent 2', sub: 'Reassessment', status: 'partial' }, { label: 'CRC Review', sub: 'Human review', status: 'pending' }, { label: 'Agent 4', sub: 'Coordination', status: 'unavailable' },
  ],
  activity: [
    { time: '09:42', name: 'Trial search completed', agent: 'Agent 1', detail: '6 sample matches from fictional records', kind: 'success' },
    { time: '09:39', name: 'Screening completed', agent: 'Agent 2', detail: '2 met · 1 unknown · sample criteria', kind: 'success' },
    { time: '09:36', name: 'Patient response received', agent: 'Agent 3', detail: 'Fictional response collected · handoff simulated', kind: 'info' },
    { time: '09:34', name: 'Reassessment triggered', agent: 'Agent 2', detail: 'Demo workflow event · outcome not confirmed', kind: 'pending' },
    { time: '09:30', name: 'Agent started', agent: 'Agent 1', detail: 'Demo session initialized', kind: 'info' },
  ], errors: []
};
