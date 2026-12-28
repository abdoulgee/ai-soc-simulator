# UI/UX Design Specification
# AI SOC Simulator

Version: 1.0

## 1. Design Vision

The application should look and feel like a professional cybersecurity operations platform.

The interface should communicate:
- Security operations.
- Technical precision.
- Real-time monitoring.
- Professional investigation workflows.
- Clear operational status.

Avoid making the interface look like a generic AI chatbot or a gaming dashboard.

The design should be modern, clean, technical, and easy to navigate.

## 2. Design Direction

### Visual Style
- Dark-first interface.
- Professional SOC dashboard aesthetic.
- Minimal visual clutter.
- Clear information hierarchy.
- Compact but readable data tables.
- Subtle borders and separators.
- Consistent spacing.
- Carefully selected status colours.

### Colour Palette

Suggested dark theme:

- Main background: #0B1020
- Sidebar background: #0F172A
- Card background: #111C31
- Elevated background: #17243A
- Primary accent: #3B82F6
- Secondary accent: #8B5CF6
- Success: #22C55E
- Warning: #F59E0B
- Critical: #EF4444
- Main text: #F1F5F9
- Secondary text: #94A3B8
- Borders: #263449

Use colours consistently.

Do not use red for ordinary information. Reserve it for critical severity, dangerous operations, and important warnings.

### Typography
Use a clean modern sans-serif font.

Recommended:
- Inter
- Geist
- IBM Plex Sans

Use monospace typography for:
- Event IDs.
- IP addresses.
- Rule IDs.
- Timestamps where appropriate.
- Raw event JSON.
- Technical identifiers.

## 3. Application Layout

Use a persistent left sidebar and a main content area.

### Sidebar

Include:

- Logo and application name.
- Overview.
- SOC Dashboard.
- Scenarios.
- Exercises.
- Investigations.
- Reports.
- Integrations.
- AI Providers.
- Settings.

At the bottom:
- Application version.
- Backend connection status.
- Wazuh connection status.

The sidebar should support a compact mode.

## 4. Main Screens

### 4.1 Initial Setup

Purpose: Help the user configure the application.

Sections:

1. Welcome.
2. Wazuh Manager connection.
3. Wazuh Indexer connection.
4. AI provider configuration.
5. Connection testing.
6. Finish setup.

Requirements:
- Clear input labels.
- Password masking.
- Test Connection buttons.
- Loading states.
- Useful error messages.
- Connection status indicators.

Do not make AI provider setup mandatory for basic Wazuh alert viewing.

### 4.2 Overview Dashboard

Purpose: Give the user an overview of the training environment.

Display:
- Wazuh connection status.
- Indexer connection status.
- AI provider status.
- Active exercise.
- Total exercises.
- Average score.
- Recent exercises.
- Recent alerts.
- Scenario recommendations.

The dashboard must display actual application data.

Do not populate production dashboard metrics with invented values.

For a new installation, show a useful empty state.

### 4.3 SOC Dashboard

This is the main analyst workspace.

Recommended layout:

Top section:
- Page title.
- Wazuh connection indicator.
- Alert count.
- Active exercise status.

Main area:
- Alert table.
- Severity distribution.
- Alert filters.
- Time range filter.

Alert table columns:
- Severity.
- Timestamp.
- Rule ID.
- Description.
- Agent.
- Source.
- Exercise association.

Selecting an alert opens a detail panel.

Alert detail panel:
- Alert information.
- Rule information.
- Agent information.
- Event details.
- Raw JSON.
- Related alerts.
- Investigation action.

Clearly label synthetic records.

### 4.4 Scenario Library

Display scenarios as cards or a structured list.

Each scenario should show:
- Name.
- Description.
- Difficulty.
- Estimated duration.
- Telemetry mode.
- Learning objectives.
- Required environment.
- Risk classification.

Provide filters:
- Difficulty.
- Category.
- Telemetry mode.
- Duration.

Scenario detail page should show:
- Full description.
- Learning objectives.
- Required setup.
- Expected evidence.
- Safety information.
- Start exercise action.

Require user confirmation before starting a simulation that performs native endpoint activity.

### 4.5 Exercise Workspace

This is the central training experience.

Show:
- Exercise name.
- Scenario objective.
- Current status.
- Elapsed time.
- Progress.
- Simulation activity.
- Recent Wazuh alerts.
- Action execution history.

Controls:
- Start.
- Pause.
- Resume.
- Stop.

The Stop action should be visually distinct and require confirmation.

The workspace should make it clear whether an action is:
- Proposed.
- Awaiting approval.
- Approved.
- Running.
- Completed.
- Rejected.
- Failed.

Never display an AI-proposed action as executed before the executor confirms completion.

### 4.6 Investigation Workspace

Purpose: Provide a focused analyst environment.

Recommended sections:

1. Incident overview.
2. Alert evidence.
3. Investigation notes.
4. Related events.
5. Attack technique identification.
6. Impact assessment.
7. Recommended response.
8. Final submission.

Allow the analyst to:
- Add notes.
- Mark evidence as relevant.
- Link related alerts.
- Record hypotheses.
- Identify affected endpoints.
- Document findings.

Keep the interface organised. Avoid putting every field into one long form.

### 4.7 Evaluation Results

Display:
- Overall score.
- Performance level.
- Category breakdown.
- Correct findings.
- Missed findings.
- Incorrect conclusions.
- Evidence coverage.
- Recommended improvements.

Use charts only when they improve understanding.

Include an explanation of how the score was calculated.

Provide a link back to the investigation and exercise timeline.

### 4.8 Reports

Provide a searchable report list.

Each report should show:
- Scenario.
- Date.
- Duration.
- Score.
- Status.

Report detail should be readable and suitable for later export.

### 4.9 Integrations

Create separate configuration sections for:

- Wazuh Manager.
- Wazuh Indexer.

Show connection status independently.

Include:
- URL.
- Port.
- Username.
- Password.
- TLS configuration.
- Certificate options.
- Test connection.
- Last successful connection.

Do not display saved secrets in plain text.

### 4.10 AI Providers

Display supported providers as configuration cards.

Each card should show:
- Provider name.
- Connection status.
- Model.
- Last connection test.
- Configure action.

Allow the user to add, edit, test, or disable a provider.

### 4.11 Settings

Include:
- General settings.
- Theme.
- Application startup.
- Data storage.
- Logging.
- Security.
- AI preferences.
- About.

## 5. Interaction Requirements

- Use loading indicators for asynchronous requests.
- Use confirmation dialogs for dangerous operations.
- Use toast notifications for ordinary success and failure.
- Preserve investigation progress.
- Show empty states when no data exists.
- Show retry actions when appropriate.
- Do not use fake live activity.
- Do not show misleading connection states.
- Make errors understandable to non-expert users.

## 6. Responsive Behaviour

The application is primarily a desktop tool.

Support:
- Large desktop screens.
- Standard laptop screens.
- Smaller laptop screens.

Prioritise readable tables and investigation panels.

On smaller screens, collapse navigation and allow panels to stack vertically.

## 7. Accessibility

- Good colour contrast.
- Keyboard navigation.
- Visible focus states.
- Descriptive labels.
- Clear status text.
- Do not communicate severity through colour alone.
- Accessible confirmation dialogs.

## 8. Reusable Components

Create reusable components for:

- Sidebar.
- Header.
- Status indicators.
- Metric cards.
- Alert table.
- Severity badges.
- Data tables.
- Search and filters.
- Empty states.
- Error states.
- Confirmation dialogs.
- Code and JSON viewers.
- Timeline.
- Score cards.
- Charts.
- Form fields.

## 9. Design Quality Rules

- Avoid excessive gradients.
- Avoid unnecessary animations.
- Avoid excessive rounded cards.
- Avoid emoji as interface icons.
- Use consistent iconography.
- Maintain consistent spacing.
- Keep tables readable.
- Avoid unnecessary decorative elements.
- Prioritise information density without sacrificing clarity.

The finished product should feel like a serious SOC analyst tool rather than a generic SaaS admin template.