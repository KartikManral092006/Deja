import { scorecards, type Model } from "@/data/model";
import { count, oneDecimal } from "@/lib/format";
import { ALL_SEEDS } from "@/lib/route";
import { Chapter } from "@/story/Chapter";

export function Limits({ model }: { model: Model }) {
  const cards = scorecards(model, ALL_SEEDS);
  const lead = cards[model.lead];
  const ablation = model.ablation ? cards[model.ablation] : undefined;
  const baseline = model.baseline ? cards[model.baseline] : undefined;
  const naive = model.naive ? cards[model.naive] : undefined;
  const points: string[] = [
    `One small model, ${model.data.model}, running on a laptop at temperature 0. A larger model may behave differently.`,
    "Synthetic data. Attacks are far more common here than in a real bank, so results are reported per kind of customer, not as one accuracy figure.",
    model.data.backend === "meko"
      ? "Memory ran on Meko."
      : "These runs kept memory in a local stand-in for Meko. Deja also runs on Meko itself; the same comparison on Meko is the next step.",
    `${count(model.seeds.length)} simulated ${model.seeds.length === 1 ? "month" : "months"}, with no confidence intervals.`,
  ];
  if (lead && ablation) {
    points.push(
      `Confirmed patterns add a small, steady layer: ${count(lead.attack_holds - ablation.attack_holds)} more attackers held and expected takeovers down from ${oneDecimal(ablation.expected_takeovers)} to ${oneDecimal(lead.expected_takeovers)}. The main defence is the bank's own observations on the same account.`,
    );
  }
  if (lead && baseline && naive) {
    const leadTokens = lead.prompt_tokens + lead.completion_tokens;
    const baseTokens = baseline.prompt_tokens + baseline.completion_tokens;
    const naiveTokens = naive.prompt_tokens + naive.completion_tokens;
    if (baseTokens > 0 && naiveTokens > 0) {
      points.push(
        `Memory costs tokens: naive memory used ${(naiveTokens / baseTokens).toFixed(1)} times the tokens of no memory, and Deja ${(leadTokens / baseTokens).toFixed(2)} times.`,
      );
    }
  }
  return (
    <Chapter
      number={6}
      kicker="Method"
      id="method"
      title="What this shows, and what it doesn't"
      intro="A careful reader should know where these numbers come from before trusting them."
    >
      <ul className="grid gap-4 md:grid-cols-2">
        {points.map((point) => (
          <li key={point} className="panel flex gap-3 p-5 text-[0.9375rem] leading-relaxed text-ink-2">
            <span aria-hidden="true" className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-gold" />
            <span>{point}</span>
          </li>
        ))}
      </ul>
    </Chapter>
  );
}
