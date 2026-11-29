# CareerSync AI frontend

The Next.js 16 App Router, React 19, TypeScript and Tailwind CSS frontend provides two workspaces. Candidates use **AI Resume Studio**, **Job Matches** and **My Applications**. Recruiters use **Job Requisitions**, **Talent Discovery** and **Applicant Pipeline**. The backend enforces role and resource permissions.

Use Node.js 20.9+ and npm. See the [repository setup](../README.md#local-setup) for service prerequisites, `npm ci`, `npm run dev` and `NEXT_PUBLIC_API_URL`. The frontend's `dev`, `lint`, `build` and `start` scripts are in [package.json](package.json). `npm run build` must finish before `npm run start`.

See the [candidate and recruiter demo checklist](../README.md#submission-demo-and-manual-smoke-checklist) and the [design system](../docs/DESIGN_SYSTEM.md).
