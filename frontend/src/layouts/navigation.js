
import {
  LayoutDashboard,
  Bot,
  UserRound,
  HeartPulse,
  FolderOpen,
  Pill,
  CalendarDays,
  Search,
  ClipboardList,
  FileText,
  MessagesSquare,
  Settings,
  Users,
  FileCheck,
  FlaskConical,
  UserCheck,
  ListTodo,
  ShieldCheck,
  BarChart3
} from 'lucide-react';

export const patientNavigation = [
  {
  title: 'Workspace',
  items: [
    ['Overview', LayoutDashboard],
    ['Analytics & Work Queue', BarChart3],
    ['AI assistant', Bot]
  ]
},
  {
    title: 'My health',
    items: [
      ['Profile', UserRound],
      ['Medical records', HeartPulse],
      ['Scans & reports', FolderOpen],
      ['Medications', Pill]
    ]
  },
  {
    title: 'Clinical research',
    items: [
      ['Clinical trials', Search],
      ['My applications', ClipboardList],
      ['Documents', FileText],
      ['Appointments', CalendarDays],
      ['Care team messages', MessagesSquare]
    ]
  },
  {
  title: 'Account',
  items: [
    ['Privacy & Security', ShieldCheck],
    ['Settings', Settings]
  ]
}
];

export const researchNavigation = [
  {
    title: 'Workspace',
    items: [
      ['Overview', LayoutDashboard],
      ['Research Dashboard', BarChart3],
      ['AI assistant', Bot]
    ]
  },
  {
    title: 'Clinical operations',
    items: [
      ['New applications', ClipboardList],
      ['Patient management', Users],
      ['Missing documents', FileCheck],
      ['Trial management', FlaskConical],
      ['Approved patients', UserCheck]
    ]
  },
  {
    title: 'Coordination',
    items: [
      ['Appointments', CalendarDays],
      ['Follow-up tasks', ListTodo],
      ['Patient communication', MessagesSquare]
    ]
  },
  {
  title: 'Account',
  items: [
    ['Privacy & Security', ShieldCheck],
    ['Settings', Settings]
  ]
}
];
const ROLE_NAVIGATION = {
  patient: patientNavigation,
  admin: researchNavigation
};

export function getNavigationForRole(role) {
  if (!Object.prototype.hasOwnProperty.call(
    ROLE_NAVIGATION,
    role
  )) {
    return [];
  }

  return ROLE_NAVIGATION[role];
}

export function canNavigate(role, label) {
  const groups = getNavigationForRole(role);

  return groups.some(group =>
    group.items.some(([itemLabel]) => itemLabel === label)
  );
}

export function getActiveNavigationPage(page) {
  if (['patient', 'admin', 'Overview'].includes(page)) {
    return 'Overview';
  }

  if (page === 'discover') {
    return 'Clinical trials';
  }

  if (page === 'chat') {
    return 'AI assistant';
  }

  return page;
}
