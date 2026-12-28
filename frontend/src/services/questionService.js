import { configuredBaseUrl } from "./communicationService.js";
import { generateDemoOptions, allowsBoth } from "./demoQuestions.js";
import { needsById } from "../data/communication.js";

export function validateQuestionResult(result, fallbackQuestion) {
  if (
    !result ||
    !Array.isArray(result.options) ||
    !result.options.length ||
    result.options.some(
      (option) =>
        !option ||
        typeof option.id !== "string" ||
        !option.id.trim() ||
        typeof option.label !== "string" ||
        !option.label.trim(),
    ) ||
    new Set(result.options.map(({ id }) => id)).size !==
      result.options.length ||
    result.options.some(({ id }) => id.startsWith("__"))
  ) {
    throw new Error("invalid-backend-response");
  }

  const question =
    typeof result.question === "string" && result.question.trim()
      ? result.question
      : fallbackQuestion;
  const both = allowsBoth(
    result.options,
    false,
    question,
    result.both === true,
  );
  const options = [...result.options];
  for (const fallback of [needsById.none, needsById.clarify]) {
    if (!options.some(({ id }) => id === fallback.id)) options.push(fallback);
  }
  return { question, options, both, multi: both || result.multi === true };
}

export function createQuestionService({ adapter, baseUrl } = {}) {
  return async function processQuestion(input, signal) {
    const question = input;
    if (!question.trim()) throw new Error("empty-question");
    signal?.throwIfAborted();
    if (baseUrl || adapter) {
      if (!adapter) throw new Error("backend-contract-unavailable");
      const result = await adapter.processQuestion(question, {
        baseUrl,
        signal,
      });
      signal?.throwIfAborted();
      return {
        ...validateQuestionResult(result, question),
        originalText: question,
        source: "backend",
      };
    }
    await new Promise((resolve, reject) => {
      const cancel = () => {
        clearTimeout(timer);
        reject(signal.reason);
      };
      const timer = setTimeout(() => {
        signal?.removeEventListener("abort", cancel);
        resolve();
      }, 900);
      signal?.addEventListener("abort", cancel, { once: true });
    });
    const result = generateDemoOptions(question);
    return {
      ...validateQuestionResult(result, question),
      originalText: question,
      source: "demo",
    };
  };
}

export const processQuestion = createQuestionService({
  baseUrl: configuredBaseUrl,
});
