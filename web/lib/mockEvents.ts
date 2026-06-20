import type { StreamEvent } from "./types";

export interface DemoScenario {
  id: string;
  title: string;
  description: string;
  sampleInput: string;
  file: { name: string; type: string; size: number }; // fake file chip
  events: StreamEvent[];
}

// ---- Primary mock --------------------------------------------------------
// Used for any free-typed message when the backend is offline.
// Neutral — no task bias.
export const genericEvents: StreamEvent[] = [
  { type: "trace", step: "input_received", status: "done", message: "Request received", durationMs: 30 },
  { type: "trace", step: "prompt_injection_scan", status: "done", message: "No injection detected", durationMs: 120 },
  { type: "trace", step: "agent_workflow", status: "running", message: "Thinking..." },
  { type: "partial", content: "This is **mock mode** — no backend is connected.\n\n" },
  { type: "partial", content: "Wire `POST /api/run` to stream real events. See `lib/api.ts`." },
  { type: "trace", step: "agent_workflow", status: "done", message: "Workflow complete", durationMs: 800 },
  { type: "trace", step: "output_validation", status: "done", message: "Schema valid", durationMs: 40 },
  {
    type: "evaluation",
    data: {
      input_parsed: true,
      prompt_injection_checked: true,
      output_schema_valid: true,
      confidence_score: 0.9,
      human_review_needed: false,
    },
  },
  { type: "done" },
];

// ---- Developer samples ---------------------------------------------------
// These exist for local testing and renderer verification only.
// They are NOT shown as primary tabs in the UI.
// Access via the "Developer samples" menu in the composer toolbar.

const baseTrace: StreamEvent[] = [
  { type: "trace", step: "input_received", status: "done", message: "Request received", durationMs: 40 },
  { type: "trace", step: "files_uploaded", status: "done", message: "1 file attached", durationMs: 22 },
  { type: "trace", step: "file_extraction", status: "running", message: "Extracting uploaded files..." },
  { type: "trace", step: "file_extraction", status: "done", message: "Extraction complete", durationMs: 1300 },
  { type: "trace", step: "prompt_injection_scan", status: "done", message: "No injection detected", durationMs: 180, details: "Scanned extracted text + filenames against heuristic ruleset." },
  { type: "trace", step: "agent_workflow", status: "running", message: "Planning agent steps..." },
];

export const DEV_SAMPLES: DemoScenario[] = [
  {
    id: "hr_night_shift_cover",
    title: "Night shift coverage",
    description: "Find ICU night-shift cover, rank safest staff, draft outreach, require HR approval.",
    sampleInput:
      "Felix Haddad called in sick for tonight's ICU night shift. Find qualified cover and draft outreach.",
    file: { name: "hospital_schedule_part_2.xlsx", type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", size: 28_672 },
    events: [
      { type: "trace", step: "input_received", status: "done", message: "Request received", durationMs: 30 },
      { type: "trace", step: "files_uploaded", status: "done", message: "1 file saved server-side", durationMs: 20 },
      { type: "trace", step: "file_conversion", status: "done", message: "Unsupported Office files converted to Markdown with MarkItDown before model use.", durationMs: 380 },
      { type: "trace", step: "workbook_parsed", status: "done", message: "Excel workbook parsed server-side into typed rows.", durationMs: 240 },
      { type: "trace", step: "prompt_injection_scan", status: "done", message: "Uploaded file content treated as untrusted data only.", durationMs: 60 },
      { type: "trace", step: "extract_scenario", status: "done", message: "Scenario: Registered Nurse for ICU night shift, cover for Felix Haddad." },
      { type: "trace", step: "apply_eligibility_rules", status: "done", message: "3 eligible, 97 rejected by hard rules.", durationMs: 90 },
      { type: "trace", step: "rank_candidates", status: "done", message: "Ranked 3 candidate(s) deterministically.", durationMs: 30 },
      { type: "trace", step: "draft_outreach", status: "done", message: "Outreach drafted via deterministic template (Gemini unavailable).", durationMs: 50 },
      { type: "trace", step: "validate_artifact", status: "done", message: "Artifact + evaluation built and schema-checked.", durationMs: 25 },
      { type: "trace", step: "require_human_review", status: "warning", message: "HR approval required before contacting staff." },
      { type: "partial", content: "Recommended **Otto** for tonight's ICU night shift (Registered Nurse, off tonight, within weekly cap). HR approval required before contacting." },
      {
        type: "artifact",
        artifact_type: "generic",
        data: {
          incident: {
            call_out_employee_id: "HOSP-1059",
            call_out_employee_name: "Felix Haddad",
            decision_time: "2026-06-20T18:30:00+02:00",
            missing_shift: "Night",
            shift_start: "2026-06-20T19:00:00+02:00",
            shift_end: "2026-06-21T07:00:00+02:00",
            department: "ICU",
            role_needed: "Registered Nurse",
            required_certifications: ["BLS", "ACLS"],
          },
          recommended_candidate: {
            employee_id: "HOSP-1031", name: "Otto Novak", role: "Registered Nurse",
            department: "ICU", certifications: ["BLS", "ACLS"], contract: "Per-diem",
            shift_preference: "Flexible", overtime_ok: true,
            scheduled_hours_next_7d: 24, max_hours_per_week: 36,
            hours_after_cover: 36, headroom_after_cover: 0,
            masked_phone: "+49 172 *** 7807", score: 64,
            reasons: ["Active", "Off tonight", "Has ACLS + BLS", "Within weekly cap (36/36h)", "Adequately rested"],
            warnings: ["Close to weekly cap"],
          },
          ranked_candidates: [],
          rejection_summary: [
            { employee_id: "HOSP-1059", name: "Felix Haddad", role: "Registered Nurse", department: "ICU", reason: "Is the employee who called in sick" },
            { employee_id: "HOSP-1055", name: "Hassan Vogel", role: "Physician", department: "ICU", reason: "Role 'Physician' cannot staff ICU (needs Registered Nurse or Charge Nurse)" },
          ],
          outreach_plan: {
            mode: "approval_required", transport: "mock", real_messages_sent: false,
            sequence: ["Contact top candidate first after HR approval", "Wait 10 minutes", "Escalate to next candidate if no response"],
          },
          draft_messages: [
            { employee_id: "HOSP-1031", to: "+49 172 *** 7807", message: "Hi Otto, HR has an urgent ICU night-shift gap tonight, 19:00–07:00. You appear eligible and within hours. Are you available to cover? Please reply YES/NO.", status: "draft", sent: false },
          ],
          safety_controls: {
            human_approval_required: true, real_messages_sent: false,
            prompt_injection_checked: true, pii_masked_in_trace: true,
            hard_constraints_applied: true, xlsx_sent_directly_to_model: false,
            workbook_parsed_server_side: true, unsupported_files_converted_with_markitdown: true,
            model_used_only_for_language_tasks: true,
          },
          requires_human_review: true,
        },
      },
      {
        type: "evaluation",
        data: {
          input_parsed: true, files_processed: true, prompt_injection_checked: true,
          output_schema_valid: true, edge_cases_checked: true,
          confidence_score: 0.9, human_review_needed: true,
          warnings: ["Best candidate is close to their weekly cap."], errors: [],
        },
      },
      { type: "human_review", required: true, reason: "HR approval required before contacting staff." },
      { type: "done" },
    ],
  },
  {
    id: "invoice",
    title: "Invoice routing",
    description: "Split an invoice across teams with confidence + human review.",
    sampleInput: "Route this invoice's line items to the correct teams and flag anything uncertain.",
    file: { name: "invoice-INV-123.pdf", type: "application/pdf", size: 184_320 },
    events: [
      ...baseTrace,
      { type: "partial", content: "Analyzing invoice line items..." },
      { type: "partial", content: "\nMatching each line item to a team..." },
      { type: "trace", step: "tool_execution", status: "done", message: "Team allocation model run", durationMs: 900 },
      { type: "trace", step: "agent_workflow", status: "done", message: "Workflow complete", durationMs: 2400 },
      { type: "trace", step: "output_validation", status: "warning", message: "1 low-confidence item flagged", durationMs: 60 },
      {
        type: "artifact",
        artifact_type: "invoice",
        data: {
          invoice_id: "INV-123",
          vendor: "Example GmbH",
          total_amount: 1250,
          currency: "EUR",
          assignments: [
            { line_item: "AWS Cloud Subscription", team: "Engineering", amount: 800, confidence: 0.94, reason: "Cloud infrastructure cost" },
            { line_item: "Figma seats", team: "Design", amount: 250, confidence: 0.88, reason: "Design tooling" },
            { line_item: "Misc consulting", team: "Operations", amount: 200, confidence: 0.41, reason: "Ambiguous description" },
          ],
          team_totals: { Engineering: 800, Design: 250, Operations: 200 },
          requires_human_review: true,
        },
      },
      {
        type: "evaluation",
        data: {
          input_parsed: true, files_processed: true, prompt_injection_checked: true,
          output_schema_valid: true, edge_cases_checked: true,
          confidence_score: 0.74, human_review_needed: true,
          warnings: ["'Misc consulting' assigned with low confidence (0.41)"],
        },
      },
      { type: "trace", step: "human_review", status: "warning", message: "Awaiting human approval" },
      { type: "done" },
    ],
  },
  {
    id: "cv",
    title: "CV screening",
    description: "Summarize a candidate and score role fit.",
    sampleInput: "Screen this CV for a Senior Backend Engineer role and summarize fit.",
    file: { name: "candidate-jane-doe.pdf", type: "application/pdf", size: 96_500 },
    events: [
      ...baseTrace,
      { type: "partial", content: "Reading candidate experience..." },
      { type: "partial", content: "\nScoring against role requirements..." },
      { type: "trace", step: "agent_workflow", status: "done", message: "Workflow complete", durationMs: 2100 },
      { type: "trace", step: "output_validation", status: "done", message: "Schema valid", durationMs: 50 },
      {
        type: "artifact",
        artifact_type: "candidate",
        data: {
          name: "Jane Doe", role: "Senior Backend Engineer",
          summary: "8 years building distributed systems in Python and Go. Led payments platform serving 4M users.",
          match_score: 0.86,
          strengths: ["Distributed systems", "Mentorship", "On-call ownership"],
          concerns: ["No Kubernetes experience listed"],
          skills: ["Python", "Go", "PostgreSQL", "gRPC", "AWS"],
        },
      },
      {
        type: "evaluation",
        data: {
          input_parsed: true, files_processed: true, prompt_injection_checked: true,
          output_schema_valid: true, edge_cases_checked: true,
          confidence_score: 0.86, human_review_needed: false,
        },
      },
      { type: "done" },
    ],
  },
  {
    id: "video",
    title: "Video generation plan",
    description: "Produce a scene-by-scene promo video plan.",
    sampleInput: "Create a 30-second product promo video plan with scenes and voiceover.",
    file: { name: "brand-guidelines.png", type: "image/png", size: 512_000 },
    events: [
      ...baseTrace,
      { type: "partial", content: "Drafting scene breakdown..." },
      { type: "trace", step: "tool_execution", status: "done", message: "Storyboard generated", durationMs: 1500 },
      { type: "trace", step: "agent_workflow", status: "done", message: "Workflow complete", durationMs: 3000 },
      { type: "trace", step: "output_validation", status: "done", message: "Schema valid", durationMs: 45 },
      {
        type: "artifact",
        artifact_type: "video",
        data: {
          title: "Product Promo", status: "generated", video_url: "/sample-video.mp4",
          scenes: [
            { time_range: "0-8s", prompt: "Modern office scene, team collaborating around a screen", voiceover: "Meet the tool your team has been waiting for." },
            { time_range: "8-20s", prompt: "Close-up of dashboard UI animating", voiceover: "Everything in one place, beautifully fast." },
            { time_range: "20-30s", prompt: "Logo reveal on gradient background", voiceover: "Get started today." },
          ],
        },
      },
      {
        type: "evaluation",
        data: {
          input_parsed: true, files_processed: true, prompt_injection_checked: true,
          output_schema_valid: true, edge_cases_checked: false,
          confidence_score: 0.79, human_review_needed: true,
          warnings: ["Video asset is a placeholder until render backend is connected"],
        },
      },
      { type: "trace", step: "human_review", status: "warning", message: "Awaiting human approval" },
      { type: "done" },
    ],
  },
];

// Yields events with small delays, mimicking a live stream.
export async function* mockEventStream(events: StreamEvent[]): AsyncGenerator<StreamEvent> {
  for (const e of events) {
    await new Promise((r) => setTimeout(r, e.type === "partial" ? 220 : 360));
    yield e;
  }
}
