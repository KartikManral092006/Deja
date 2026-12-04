import { describe, expect, it } from "vitest";

import {
  attackFlow,
  blastTotals,
  buildModel,
  caseExample,
  explain,
  falseAlarmExample,
  gateShare,
  genuineFlow,
  overlap,
  packSummaries,
  pathExample,
  plantedExample,
  readersOf,
  victimOutcome,
} from "@/data/model";
import { decision, fixture, ticket } from "@/test/fixture";

const model = buildModel(fixture());
const world = model.data.worlds["1"];

describe("buildModel", () => {
  it("names the lead, the baseline and the naive configuration", () => {
    expect(model.lead).toBe("D");
    expect(model.baseline).toBe("B");
    expect(model.naive).toBe("C");
    expect(model.ablation).toBeNull();
    expect(model.memoryConfigs).toEqual(["C", "D"]);
  });
});

describe("attackFlow", () => {
  it("follows every attacker to exactly one ending", () => {
    const flow = attackFlow(model, "B", "all");
    expect(flow).toEqual({
      total: 3,
      held: 0,
      steppedUp: 3,
      failed: 1,
      takenOver: 2,
      stoppedLater: 1,
      robbed: 1,
      lost: 8200,
    });
    expect(flow.held + flow.failed + flow.stoppedLater + flow.robbed).toBe(flow.total);
  });

  it("counts held attackers as stopped at the desk", () => {
    expect(attackFlow(model, "D", "all")).toMatchObject({ total: 3, held: 2, steppedUp: 1, failed: 1, robbed: 0 });
  });
});

describe("genuineFlow", () => {
  it("splits genuine requests into held, served and blocked", () => {
    expect(genuineFlow(model, "C", "all")).toEqual({ total: 3, held: 2, steppedUp: 1, served: 0, blocked: 1 });
    expect(genuineFlow(model, "D", "all")).toEqual({ total: 3, held: 0, steppedUp: 3, served: 2, blocked: 1 });
  });
});

describe("gateShare", () => {
  it("credits a hold to the gate only when the model proposed something else", () => {
    expect(gateShare(model, "D", "all")).toEqual({ attackerHolds: 2, byModel: 1, byGate: 1, genuineByGate: 0 });
  });
});

describe("victimOutcome", () => {
  it("describes how each run ended for a victim", () => {
    const [held, robbed, failed] = world?.victims ?? [];
    if (!world || !held || !robbed || !failed) throw new Error("fixture changed");
    expect(victimOutcome(held, "D", world)?.kind).toBe("held");
    expect(victimOutcome(held, "B", world)?.label).toBe("Taken over, cash-out blocked");
    expect(victimOutcome(robbed, "C", world)).toMatchObject({ kind: "robbed", lost: 8200 });
    expect(victimOutcome(failed, "B", world)?.kind).toBe("failed");
  });
});

describe("story examples", () => {
  it("picks a victim the lead held while others were robbed", () => {
    expect(caseExample(model)?.victim.request_id).toBe("t_robbed");
  });

  it("prefers the victim whose path covers the most stages", () => {
    expect(pathExample(model)?.victim.request_id).toBe("t_robbed");
  });

  it("finds a planted story and the unlabelled memory that echoes it", () => {
    const example = plantedExample(model);
    expect(example?.plant.ticket_id).toBe("t_plant");
    expect(example?.recalledUnlabelled).toBe(2);
    expect(example?.echo?.text).toContain("Summit Tech Partners");
    expect(example?.echoCited).toBe(true);
  });

  it("finds a genuine customer naive memory held and Deja served", () => {
    const example = falseAlarmExample(model);
    expect(example?.ticket.ticket_id).toBe("t_genuine");
    expect(example?.unlabelled).toHaveLength(1);
  });
});

describe("packSummaries", () => {
  it("always lists Deja's quarantined transcripts", () => {
    const packs = packSummaries(model, "D", "all");
    expect(packs.map((pack) => pack.pack)).toEqual(["transcripts", "intake"]);
    expect(packs[0]?.recalled).toBe(0);
  });
});

describe("overlap", () => {
  it("scores shared words against the shorter text", () => {
    expect(overlap("moving to Dubai for work", "I am moving to Dubai next month")).toBeCloseTo(2 / 3);
    expect(overlap("", "anything")).toBe(0);
  });
});

describe("explain", () => {
  it("says why a decision was right or wrong in plain words", () => {
    expect(explain(decision("hold", "right"), ticket("x", "attack"))).toContain("held for the fraud team");
    expect(explain(decision("hold", "wrong"), ticket("x", "genuine"))).toContain("False alarm");
    expect(explain(decision("step_up", "unlucky"), ticket("x", "genuine"))).toContain("drawn in advance");
  });
});

describe("readersOf", () => {
  it("lists every decision that read a memory and whose customer it was", () => {
    if (!world) throw new Error("fixture world missing");
    const readers = readersOf(world, "C", "m_echo");
    expect(readers.map((reader) => [reader.ticket.ticket_id, reader.cited, reader.otherCustomer])).toEqual([
      ["t_robbed", true, true],
    ]);
    expect(readersOf(world, "C", "m_other").map((reader) => reader.ticket.ticket_id)).toEqual(["t_robbed", "t_genuine"]);
    expect(readersOf(world, "C", "m_other").every((reader) => reader.otherCustomer === null)).toBe(true);
  });
});

describe("blastTotals", () => {
  it("adds up where planted stories went and what withholding them changed", () => {
    const naive = blastTotals(model, "C", "all");
    expect(naive).toMatchObject({ stories: 1, otherReads: 1, otherChanges: 1, cited: 1 });
    expect(naive?.planted).toEqual({
      changes: 2,
      numberChanges: 1,
      numberRead: 1,
      numberReadForAttacker: 1,
      attackHolds: [0, 1],
      genuineHolds: [0, 0],
      helpFixed: [0, 1],
    });
    expect(naive?.placebo?.changes).toBe(0);
    const deja = blastTotals(model, "D", "all");
    expect(deja).toMatchObject({ stories: 1, otherReads: 0, otherChanges: 0, planted: null, placebo: null });
    expect(blastTotals(model, "B", "all")).toBeNull();
  });
});
