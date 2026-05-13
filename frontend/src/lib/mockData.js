export const mockJobs = [
  {
    id: 'j1',
    title: 'Senior Frontend Developer',
    jdtext: 'We are looking for a Senior Frontend Developer with 5+ years of experience in React, TypeScript, and modern web technologies. The ideal candidate will have experience with state management, testing, and CI/CD pipelines.',
    createdby: 'recruiter1',
    createdat: '2026-02-20T10:00:00Z',
    candidateCount: 12,
    completedCount: 8,
    scoredCount: 6,
  },
  {
    id: 'j2',
    title: 'Backend Engineer (Python)',
    jdtext: 'Backend Engineer role focusing on Python, FastAPI, PostgreSQL, and AWS services. Experience with microservices architecture and API design required.',
    createdby: 'recruiter1',
    createdat: '2026-02-25T14:00:00Z',
    candidateCount: 18,
    completedCount: 12,
    scoredCount: 10,
  },
  {
    id: 'j3',
    title: 'Data Scientist',
    jdtext: 'Data Scientist with expertise in machine learning, NLP, and statistical modeling. Must have experience with Python, TensorFlow/PyTorch, and cloud ML services.',
    createdby: 'recruiter1',
    createdat: '2026-03-01T09:00:00Z',
    candidateCount: 7,
    completedCount: 3,
    scoredCount: 0,
  },
];

export const mockCandidates = [
  { id: 'c1', jobid: 'j1', name: 'Alice Johnson', email: 'alice@example.com', status: 'scored', totalscore: 87.5, cvs3path: 's3://cvs/alice.pdf', createdat: '2026-02-21T08:00:00Z', cheatFlags: 0 },
  { id: 'c2', jobid: 'j1', name: 'Bob Williams', email: 'bob@example.com', status: 'scored', totalscore: 72.3, cvs3path: 's3://cvs/bob.pdf', createdat: '2026-02-21T09:00:00Z', cheatFlags: 2 },
  { id: 'c3', jobid: 'j1', name: 'Carol Davis', email: 'carol@example.com', status: 'completed', totalscore: null, cvs3path: 's3://cvs/carol.pdf', createdat: '2026-02-22T10:00:00Z', cheatFlags: 0 },
  { id: 'c4', jobid: 'j1', name: 'David Chen', email: 'david@example.com', status: 'scored', totalscore: 91.2, cvs3path: 's3://cvs/david.pdf', createdat: '2026-02-22T11:00:00Z', cheatFlags: 1 },
  { id: 'c5', jobid: 'j1', name: 'Emma Wilson', email: 'emma@example.com', status: 'invited', totalscore: null, cvs3path: 's3://cvs/emma.pdf', createdat: '2026-02-23T08:00:00Z', cheatFlags: 0 },
  { id: 'c6', jobid: 'j2', name: 'Frank Miller', email: 'frank@example.com', status: 'scored', totalscore: 82.1, cvs3path: 's3://cvs/frank.pdf', createdat: '2026-02-26T10:00:00Z', cheatFlags: 0 },
  { id: 'c7', jobid: 'j2', name: 'Grace Lee', email: 'grace@example.com', status: 'scored', totalscore: 95.0, cvs3path: 's3://cvs/grace.pdf', createdat: '2026-02-26T11:00:00Z', cheatFlags: 0 },
];

export const mockQuestions = [
  { id: 'q1', candidateid: 'c1', questiontext: 'Can you describe your experience with React hooks and how you have used them to manage complex state in a production application?', category: 'technical', orderno: 1 },
  { id: 'q2', candidateid: 'c1', questiontext: 'Tell me about a time you had to optimize a web application for performance. What metrics did you use and what improvements did you achieve?', category: 'behavioral', orderno: 2 },
  { id: 'q3', candidateid: 'c1', questiontext: 'How would you design a component library that needs to support theming, accessibility, and SSR?', category: 'technical', orderno: 3 },
  { id: 'q4', candidateid: 'c1', questiontext: 'Describe a situation where you disagreed with a team member on a technical decision. How did you resolve it?', category: 'behavioral', orderno: 4 },
  { id: 'q5', candidateid: 'c1', questiontext: 'Explain the concept of Virtual DOM and reconciliation in React. How does it affect rendering performance?', category: 'technical', orderno: 5 },
];

export const mockAnswers = [
  { id: 'a1', candidateid: 'c1', questionid: 'q1', transcript: 'I have extensive experience with React hooks including useState, useEffect, useCallback, and useMemo. In my last project at TechCorp, I built a complex dashboard where we managed real-time data streams using custom hooks. We created a useDataStream hook that handled WebSocket connections and data normalization...', score: 8.5, feedback: 'Strong technical depth demonstrated with specific examples. The candidate shows solid understanding of hooks patterns and practical application. Could have elaborated more on error handling strategies.', createdat: '2026-02-24T10:05:00Z' },
  { id: 'a2', candidateid: 'c1', questionid: 'q2', transcript: 'At my previous company, we had a React application that had grown to serve 50,000 daily active users. Page load times had crept up to 4 seconds. I led an optimization effort where we implemented code splitting, lazy loading, and image optimization. We used Lighthouse and Web Vitals as our metrics. After the optimization, we brought load times down to 1.2 seconds...', score: 9.0, feedback: 'Excellent response with concrete metrics and measurable outcomes. The candidate demonstrates strong problem-solving methodology and awareness of industry-standard tools.', createdat: '2026-02-24T10:12:00Z' },
  { id: 'a3', candidateid: 'c1', questionid: 'q3', transcript: 'For a component library supporting theming, I would use CSS custom properties combined with a theme context provider. For accessibility, each component would follow WAI-ARIA patterns with proper roles and keyboard navigation. For SSR compatibility, I would avoid direct DOM manipulation and use isomorphic rendering patterns...', score: 8.0, feedback: 'Good architectural thinking. The candidate covers all three requirements. The SSR section could be more detailed regarding hydration challenges.', createdat: '2026-02-24T10:20:00Z' },
  { id: 'a4', candidateid: 'c1', questionid: 'q4', transcript: 'There was a situation where my colleague wanted to use Redux for state management in a relatively simple app, while I preferred React Context with useReducer. I organized a short technical comparison session where we both presented pros and cons. We agreed on React Context since the app complexity didn\'t justify Redux overhead...', score: 9.2, feedback: 'Strong interpersonal and communication skills shown. The candidate demonstrates diplomatic conflict resolution and data-driven decision making.', createdat: '2026-02-24T10:28:00Z' },
  { id: 'a5', candidateid: 'c1', questionid: 'q5', transcript: 'The Virtual DOM is an in-memory representation of the real DOM. When state changes, React creates a new Virtual DOM tree and diffs it against the previous one through reconciliation. This process uses a heuristic O(n) algorithm that compares elements by type and key. Only the differences are applied to the real DOM, minimizing expensive DOM operations...', score: 8.8, feedback: 'Solid theoretical understanding with correct explanation of the diffing algorithm complexity. The candidate could mention Fiber architecture for bonus points.', createdat: '2026-02-24T10:35:00Z' },
];

export const mockCheatLogs = [
  { id: 1, candidateid: 'c2', eventtype: 'visibilitychange', timestamp: '2026-02-24T10:08:23Z', metadata: { tabId: 'tab-1', hidden: true } },
  { id: 2, candidateid: 'c2', eventtype: 'visibilitychange', timestamp: '2026-02-24T10:08:31Z', metadata: { tabId: 'tab-1', hidden: false } },
  { id: 3, candidateid: 'c4', eventtype: 'blur', timestamp: '2026-02-24T11:15:42Z', metadata: { duration: 3200 } },
];

export const mockActivity = [
  { id: 1, type: 'candidate_scored', message: 'Alice Johnson scored 87.5 for Senior Frontend Developer', time: '2 hours ago' },
  { id: 2, type: 'interview_completed', message: 'Carol Davis completed interview for Senior Frontend Developer', time: '4 hours ago' },
  { id: 3, type: 'cvs_uploaded', message: '5 CVs uploaded for Data Scientist position', time: '1 day ago' },
  { id: 4, type: 'job_created', message: 'New job posted: Data Scientist', time: '2 days ago' },
  { id: 5, type: 'candidate_scored', message: 'Grace Lee scored 95.0 for Backend Engineer (Python)', time: '3 days ago' },
];

export const mockInterviewQuestions = [
  { id: 'iq1', questiontext: 'Tell me about your experience with the technologies listed on your resume.', category: 'behavioral', orderno: 1, audiourl: null },
  { id: 'iq2', questiontext: 'How would you design a REST API for a social media application? Walk me through the key endpoints and data models.', category: 'technical', orderno: 2, audiourl: null },
  { id: 'iq3', questiontext: 'Describe a challenging bug you encountered and how you debugged it.', category: 'behavioral', orderno: 3, audiourl: null },
  { id: 'iq4', questiontext: 'What is the difference between SQL and NoSQL databases? When would you choose one over the other?', category: 'technical', orderno: 4, audiourl: null },
  { id: 'iq5', questiontext: 'Where do you see yourself in five years and how does this role align with your career goals?', category: 'behavioral', orderno: 5, audiourl: null },
];
