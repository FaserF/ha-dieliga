import { html, type TemplateResult } from "lit";
import {
  type AutoOverviewState,
  fmtNumber,
  fmtRelative,
  fmtValue,
  type HaRepoMeta,
  type OverviewHassApi,
  renderAsyncView,
  renderStandardPanel,
  type StandardPanelDiagnosticItem,
  type StandardPanelHealthItem,
  type StandardPanelKpi,
  type StandardPanelOptions,
} from "@faserf/ha-ui";

export type StdSection = NonNullable<StandardPanelOptions["activeSection"]>;

export interface StandardViewCallbacks {
  activeSection: StdSection;
  onSectionChange: (section: StdSection) => void;
  onRefresh: () => void;
}

interface HassEntityState {
  entity_id: string;
  state: string;
  last_updated?: string;
  attributes?: Record<string, unknown>;
}

function getDomainEntities(hass: OverviewHassApi | undefined): HassEntityState[] {
  const states = (hass as { states?: Record<string, HassEntityState> } | undefined)?.states ?? {};
  return Object.values(states).filter((s) => s.entity_id.toLowerCase().includes("dieliga"));
}

function mapHealthStatus(state: string): StandardPanelHealthItem["status"] {
  const v = state.toLowerCase();
  if (v === "unavailable" || v === "error") return "err";
  if (v === "unknown") return "unknown";
  return "ok";
}

export function buildDieLigaSummary(hass: OverviewHassApi | undefined, overview: AutoOverviewState) {
  const entities = getDomainEntities(hass);
  const calendars = entities.filter((e) => e.entity_id.startsWith("calendar."));
  const sensors = entities.filter((e) => e.entity_id.startsWith("sensor."));
  const sortedUpdates = entities
    .map((e) => e.last_updated)
    .filter((t): t is string => Boolean(t))
    .sort();
  const latestUpdate = sortedUpdates[sortedUpdates.length - 1];

  return {
    entities,
    calendarCount: calendars.length,
    sensorCount: sensors.length,
    deviceCount: Object.keys(overview.devices ?? {}).length,
    latestUpdate,
  };
}

export function renderCustomView(
  meta: HaRepoMeta,
  hass?: OverviewHassApi,
  overview?: AutoOverviewState,
  callbacks?: StandardViewCallbacks,
): TemplateResult {
  const state: AutoOverviewState = overview ?? { loading: false, error: "", entities: [], devices: {}, query: "", platformFilter: "all", expandedEntityIds: {} };
  const activeSection: StdSection = callbacks?.activeSection ?? "status";
  const summary = buildDieLigaSummary(hass, state);

  return html`
    <div class="ha-tab-enter std-view-wrap">
      ${renderAsyncView(
        {
          loading: state.loading,
          error: state.error || undefined,
          data: { summary },
          isEmpty: () => false,
          errorHeading: "Unable to load Die Liga data",
          retryLabel: "Retry",
        },
        {
          skeletonCount: 4,
          onRetry: () => callbacks?.onRefresh(),
          renderData: ({ summary: s }: { summary: typeof summary }) => {
            const kpis: StandardPanelKpi[] = [
              {
                id: "entities",
                label: "Tracked Entities",
                value: fmtNumber(s.entities.length),
                sub: `${fmtNumber(s.deviceCount)} team/league device(s)`,
              },
              {
                id: "calendars",
                label: "Match Calendars",
                value: fmtNumber(s.calendarCount),
                sub: "Scheduled fixtures & dates",
                tone: "accent",
              },
              {
                id: "sensors",
                label: "League Sensors",
                value: fmtNumber(s.sensorCount),
                sub: "Standings & match telemetry",
              },
              {
                id: "updated",
                label: "Last Update",
                value: s.latestUpdate ? fmtRelative(s.latestUpdate) : "—",
                sub: "Cloud polling status",
              },
            ];

            const health: StandardPanelHealthItem[] = s.entities.map((e: HassEntityState) => ({
              id: e.entity_id,
              label: String(e.attributes?.friendly_name ?? e.entity_id),
              status: mapHealthStatus(e.state),
              detail: `${e.entity_id} · ${fmtValue(e.state)}`,
              updatedAt: e.last_updated,
            }));

            const diagnostics: StandardPanelDiagnosticItem[] = [
              { label: "Domain", value: meta.domain },
              { label: "Version", value: meta.version },
              { label: "Entities", value: s.entities.length },
              { label: "Calendars", value: s.calendarCount },
              { label: "Sensors", value: s.sensorCount },
              { label: "Devices", value: s.deviceCount },
              { label: "Last Updated", value: s.latestUpdate ? fmtRelative(s.latestUpdate) : "—" },
            ];

            return renderStandardPanel({
              title: meta.name,
              subtitle: "League standings, upcoming fixtures, calendars, and polling health",
              version: meta.version,
              githubRepo: meta.githubRepo || "FaserF/ha-dieliga",
              activeSection,
              onSectionChange: callbacks?.onSectionChange,
              onRefresh: callbacks?.onRefresh,
              kpis,
              health,
              diagnostics,
              configContent: html`
                <div class="ha-std-card">
                  <p class="std-config-copy">
                    Configure tracked leagues, teams, and update intervals in Home Assistant integration options.
                  </p>
                  <div class="std-config-actions">
                    <a class="std-link-btn" href="/config/integrations/integration/dieliga">
                      Open Integration Settings
                    </a>
                  </div>
                </div>
              `,
              aboutContent: html`
                <p class="std-config-copy">
                  Tracks Die Liga fixtures, match calendars, and standings directly inside Home Assistant.
                </p>
              `,
            });
          },
        },
      )}
    </div>
  `;
}
