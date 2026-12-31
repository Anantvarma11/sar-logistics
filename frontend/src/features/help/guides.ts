import type { Permission } from '@/api/auth'

export interface Part {
  title: string
  text: string[]
  /** What the steps need. The page marks a part the visitor can't do. */
  needs?: Permission
  /** Shows every data quality rule here, from rules.json. */
  showsRules?: boolean
}

export interface Guide {
  key: string
  title: string
  summary: string
  /** The page it explains. */
  page: { to: string; label: string }
  parts: Part[]
}

/** Written from the running app, with its own labels. */
export const GUIDES: Guide[] = [
  {
    key: 'start',
    title: 'Getting started',
    summary: 'What each page is for.',
    page: { to: '/', label: 'Home' },
    parts: [
      {
        title: 'The five pages',
        text: [
          'Home shows the key figures and what needs attention first. Every line opens the page it comes from.',
          'Data Hub shows how the file was cleaned, what is wrong with it, and what to send back to branches.',
          'Dashboard shows revenue, gross profit and jobs by zone, month, branch, salesperson and trade lane.',
          'CRM holds enquiries and their follow-up dates.',
          'Settings holds appearance, the organization and its teams, users and roles, project access, help and support.',
        ],
      },
      {
        title: 'Which data you see',
        text: [
          'Shared datasets belong to projects. You can open them when you, or a team you are in, have access to the project. Otherwise pages say "No dataset available".',
          'Home always shows a shared dataset. If you upload a file, you open it from the Data Hub, and only your account sees it.',
          'All dates and times are in India time. All amounts are in rupees.',
        ],
      },
    ],
  },
  {
    key: 'dashboard',
    title: 'Reading the Dashboard',
    summary: 'Filters, job lists, and what each figure means.',
    page: { to: '/dashboard', label: 'Dashboard' },
    parts: [
      {
        title: 'Filters and job lists',
        needs: 'dashboard.view',
        text: [
          'Choose one or more values in a filter, and every figure on the page follows. The address keeps your filters, so you can bookmark it.',
          'A filter without a matching column in the file is switched off and says why.',
          'To see the jobs behind a figure, select a name in a ranking, a month under "Show as a table", or a line under "Needs attention".',
        ],
      },
      {
        title: 'What each figure means',
        text: [
          'Jobs: cleaned jobs only. Exact copies and jobs on hold are left out.',
          'Revenue and Cost: the total of the amounts that are present. A missing amount is never counted as 0 for a job; it is simply not there.',
          'Gross profit: revenue minus cost, for jobs that have both.',
          'GP %, called Margin on Home: total gross profit divided by total revenue, for jobs that have both amounts. It is never an average of percentages.',
          'Invoice to payment: the average number of days from invoice to payment, for paid jobs. A payment dated before its invoice is left out.',
        ],
      },
      {
        title: 'What "Needs attention" checks',
        text: [
          'Negative margin: the cost is higher than the revenue.',
          'Unpaid for more than 60 days: invoiced and not paid, counted to the latest date in the file and not to today.',
          'Delivered with no invoice: the status is Delivered and there is no invoice date.',
          'No salesperson, No customer name, Revenue or cost missing: the file leaves these empty.',
        ],
      },
      {
        title: 'Why something says "Unavailable"',
        text: [
          'The file doesn\'t have the columns that figure needs. "Unavailable" never means zero, and the page names the missing column.',
        ],
      },
    ],
  },
  {
    key: 'data-hub',
    title: 'Using the Data Hub',
    summary: 'Uploading, the quality score, the 16 rules and corrections for branches.',
    page: { to: '/data-hub', label: 'Data Hub' },
    parts: [
      {
        title: 'Uploading a file',
        needs: 'data.upload',
        text: [
          'Select "Upload a file" and choose an Excel (.xlsx) or CSV file of up to 2 MB, 5,000 rows and 100 columns.',
          'The app suggests which column holds what. Check each one, and choose "Not in this file" where there is none.',
          "Confirm what the file doesn't say, such as whether the date is a shipment or a booking date, and that the amounts are in rupees.",
          'The same file with the same choices is not processed twice. You get the result that already exists.',
        ],
      },
      {
        title: 'What happens to each row',
        needs: 'data.view',
        text: [
          'Every row is saved exactly as it was in the file. Then it is counted, excluded (an exact copy of another row) or put on hold (a question needs an answer first). The three always add up to the rows received.',
          'The Records tab shows both versions: as in the file, and after cleaning.',
        ],
      },
      {
        title: 'The quality score',
        text: [
          'The share of rows that arrived clean. A row doesn\'t count as clean when a rule marked "lowers the quality score" found something in it. The Issues tab says this for each rule.',
        ],
      },
      { title: 'Every rule, R01 to R16', text: ['What each rule looks for, what is done, and why.'], showsRules: true },
      {
        title: 'Sending corrections',
        needs: 'data.view',
        text: [
          'The "Send to branches" tab lists what each zone code should correct in its own file. Select "Download CSV" to get the list as a file. The app doesn\'t send it to anyone.',
        ],
      },
    ],
  },
  {
    key: 'crm',
    title: 'Working with enquiries',
    summary: 'Adding an enquiry, its stages, and when a follow-up is overdue.',
    page: { to: '/crm', label: 'CRM' },
    parts: [
      {
        title: 'Adding an enquiry',
        needs: 'crm.edit',
        text: [
          'Select "Add enquiry" and fill in every box. It starts in the New stage.',
          'You see only the enquiries of the account you are signed in with. On a shared account, that means everyone who uses it.',
          '"Add sample enquiries" adds fictional ones, which carry a "Sample" label.',
        ],
      },
      {
        title: 'Stages',
        needs: 'crm.edit',
        text: [
          'New moves to Quoted, and Quoted moves to Won or Lost. No other move exists.',
          "Won and Lost are final: the enquiry can't be edited or moved after that. Each move is kept in the stage history.",
        ],
      },
      {
        title: 'How overdue is worked out',
        text: [
          'An open enquiry is overdue when its follow-up date is before today in India, and due today when it is today. Won and lost enquiries need no follow-up.',
        ],
      },
    ],
  },
  {
    key: 'home',
    title: 'What Home puts first',
    summary: 'How "Needs attention" sets its priorities.',
    page: { to: '/', label: 'Home' },
    parts: [
      {
        title: 'The fixed priorities',
        text: [
          'High: overdue follow-ups, jobs on hold and jobs with a negative margin. A customer is waiting past the agreed date, or money is missing or being lost.',
          'Medium: follow-ups due today, access requests waiting for you, jobs with no salesperson or no customer, and questions that only SAR can answer.',
          "Low: corrections for branches, which don't stop the review.",
          'A line with nothing in it is left out. One job can be in more than one line, so the lines are never added up.',
        ],
      },
      {
        title: 'What you see depends on your roles',
        text: [
          "A part of Home that shows data you can't open is left out. If one part fails to load, the others still work.",
        ],
      },
    ],
  },
  {
    key: 'access',
    title: 'Roles and requesting access',
    summary: 'What decides which pages you can use, and how to ask for more.',
    page: { to: '/settings/access/requests', label: 'Access Requests' },
    parts: [
      {
        title: 'Roles and permissions',
        text: [
          'A role is a set of permissions. You can hold several roles, and you can do everything they allow together.',
          'My Profile, under "Roles & Permissions", lists what you can do and which role gives it.',
        ],
      },
      {
        title: 'Asking for a role or a project',
        text: [
          'Open Access Requests, select "New request", choose a role or a project, and say why you need it.',
          'A request is Pending, then In Progress once someone starts the review, then Approved or Rejected. A rejection always has a note.',
          "Approved access works at once. You don't have to sign in again.",
        ],
      },
      {
        title: 'Deciding requests',
        needs: 'requests.decide',
        text: [
          '"Waiting for me" lists the requests nobody has taken, and those you started. Approving a role also needs permission to manage users. Approving a project needs you to be able to open it yourself.',
          "Nobody can decide their own request, or give a permission they don't have.",
        ],
      },
      {
        title: 'Projects and teams',
        text: [
          'A role decides which pages open. A project decides which shared datasets you see there. You need both.',
          'Access to a project is given to a user or to a whole team, under Project Access. Someone who joins a team can open its projects, and loses that when they leave the team or the team is deactivated.',
          'A file you upload never joins a project. Only your account sees it.',
        ],
      },
      {
        title: 'Reviewing who has access',
        needs: 'reviews.manage',
        text: [
          'Under Access Reviews, "New review" copies who has access now: everyone, one role or one project. Mark each line Keep, or Remove with a note.',
          '"Complete review" first lists exactly what will change. Then all removals happen together, or none do. A removal that a rule forbids is marked Blocked, with the reason.',
          'You can\'t decide about yourself. Those lines need another reviewer, and otherwise the report says "Not reviewed".',
        ],
      },
      {
        title: 'Adding users and changing roles',
        needs: 'users.manage',
        text: [
          'Under Users, "Add user" makes an account with a temporary password, shown once. Pass it on yourself, because the app sends no email.',
          'A new user opens no shared dataset until they, or a team they are in, get access to a project.',
          'A user is never deleted, because the history refers to them. Deactivating one ends all their sessions at once.',
        ],
      },
    ],
  },
  {
    key: 'account',
    title: 'Your account',
    summary: 'Password, sessions and shared accounts.',
    page: { to: '/profile', label: 'My Profile' },
    parts: [
      {
        title: 'Password',
        text: [
          'Open My Profile and select "Change password". Use at least 8 characters, and not a very common password or your username. Your other sessions end.',
          'After 5 wrong passwords within 15 minutes, you have to wait before trying again.',
          'Forgotten it? An administrator can reset it and give you a temporary one.',
        ],
      },
      {
        title: 'Sessions',
        text: [
          'You are signed out after 2 hours without activity, and after 12 hours in any case, unless an administrator chose shorter limits. SSO & Security shows the limits in use. My Profile shows how many other sessions you have, and can end them.',
        ],
      },
      {
        title: 'Notices',
        text: [
          'The "Notices" button on Home shows how many are unread. They tell you when a request changes or needs you, and when your password, roles or account status change.',
          'Under Notifications you can switch off the first kinds. The app sends nothing by email, SMS or WhatsApp.',
        ],
      },
      {
        title: 'Shared accounts',
        text: [
          'Several people use a shared account, so they see the same enquiries, uploads and support requests.',
          'Its details and password can only be changed by an administrator, and it can never hold a role that manages others.',
        ],
      },
    ],
  },
  {
    key: 'support',
    title: 'Support, and what is not connected',
    summary: 'Asking a question, and what this app does not do.',
    page: { to: '/settings/support', label: 'Support' },
    parts: [
      {
        title: 'Asking a question',
        text: [
          'Open Support and select "New request". An administrator answers it there. It is Open, then In Progress, then Resolved. You can open it again with a message.',
          'The app never attaches figures or names by itself. You may attach the address of the page you came from.',
        ],
      },
      {
        title: 'What this app is not connected to',
        text: [
          'No email service: nothing is ever sent by email.',
          'No outside help desk: support requests stay in this app.',
          'No HR system: users are added by hand.',
          'No company sign-in: everyone uses a username and password.',
          'No exchange rates: jobs in another currency are put on hold and never converted.',
        ],
      },
    ],
  },
]
