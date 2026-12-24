import { describe, expect, it } from "vitest";
import { resolveInitialPanelRoute } from "@faserf/ha-ui";
import { buildDieLigaSummary } from "./views/custom-view";

describe("ha-dieliga", () => {
  it("resolves initial panel route", () => {
    expect(resolveInitialPanelRoute({ startTab: "overview" }, "")).toEqual({
      tab: "overview",
      sysTab: "config",
    });
  });

  it("counts league calendars and sensors", () => {
    const summary = buildDieLigaSummary(
      {
        states: {
          "calendar.dieliga_schedule": {
            entity_id: "calendar.dieliga_schedule",
            state: "on",
          },
          "sensor.dieliga_standings": {
            entity_id: "sensor.dieliga_standings",
            state: "1",
          },
        },
      } as never,
      { loading: false, error: "", entities: [], devices: { league: { id: "league" } } as never, query: "", platformFilter: "all", expandedEntityIds: {} },
    );
    expect(summary.calendarCount).toBe(1);
    expect(summary.sensorCount).toBe(1);
    expect(summary.deviceCount).toBe(1);
  });
});
