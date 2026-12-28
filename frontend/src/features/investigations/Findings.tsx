import { CONTROL_CLASS, TextField } from "@/components/common/Field";
import type { Answer, InvestigationWork, ScenarioTask } from "@/types/api";

export function isAnswered(answer: Answer | undefined): boolean {
  return typeof answer === "string" ? answer.trim() !== "" : !!answer?.length;
}

interface QuestionProps {
  task: ScenarioTask;
  answer: Answer | undefined;
  isLocked: boolean;
  onAnswer: (answer: Answer) => void;
}

function Question({ task, answer, isLocked, onAnswer }: QuestionProps) {
  if (task.type === "text") {
    return (
      <div className="space-y-2 rounded border border-line bg-card p-4">
        <label htmlFor={`task-${task.id}`} className="block font-medium">
          {task.prompt}
        </label>
        <textarea
          id={`task-${task.id}`}
          rows={8}
          maxLength={10_000}
          readOnly={isLocked}
          value={typeof answer === "string" ? answer : ""}
          onChange={(event) => onAnswer(event.target.value)}
          className={`${CONTROL_CLASS} w-full`}
        />
      </div>
    );
  }
  const selected = Array.isArray(answer) ? answer : [];
  const isMultiple = task.type === "multiple_choice";
  return (
    <fieldset disabled={isLocked} className="rounded border border-line bg-card px-4 pb-4">
      {/* Floating keeps the legend inside the border. */}
      <legend className="float-left mb-3 w-full pt-4 font-medium">
        {task.prompt}
        {isMultiple && <span className="block font-normal text-muted">Select all that apply.</span>}
      </legend>
      <div className="clear-both space-y-2">
        {task.options.map((option) => (
          <label key={option.id} className="flex items-start gap-2.5">
            <input
              type={isMultiple ? "checkbox" : "radio"}
              name={`task-${task.id}`}
              checked={selected.includes(option.id)}
              onChange={(event) => {
                if (!isMultiple) onAnswer([option.id]);
                else if (event.target.checked) onAnswer([...selected, option.id]);
                else onAnswer(selected.filter((id) => id !== option.id));
              }}
              className="mt-1 accent-accent"
            />
            {option.label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

interface Props {
  tasks: ScenarioTask[];
  work: InvestigationWork;
  isLocked: boolean;
  onAnswer: (taskId: string, answer: Answer) => void;
  onAffectedSystems: (value: string) => void;
}

export function Findings({ tasks, work, isLocked, onAnswer, onAffectedSystems }: Props) {
  return (
    <div className="space-y-4">
      <div className="rounded border border-line bg-card p-4">
        <TextField
          id="affected-systems"
          label="Affected systems"
          hint="Computers and accounts that need attention. This field is not scored."
          maxLength={500}
          readOnly={isLocked}
          value={work.affected_systems}
          onChange={(event) => onAffectedSystems(event.target.value)}
        />
      </div>
      {tasks.map((task) => (
        <Question
          key={task.id}
          task={task}
          answer={work.answers[task.id]}
          isLocked={isLocked}
          onAnswer={(answer) => onAnswer(task.id, answer)}
        />
      ))}
    </div>
  );
}
