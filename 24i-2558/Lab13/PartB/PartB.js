const _1 = async () => {
const {default: vegaEmbed} = await import("https://esm.sh/vega-embed").then((module) => {
  if (!("default" in module)) throw new SyntaxError(`export 'default' not found`);
  return module;
});

async function draw(spec) {
  const box = document.createElement("div");
  await vegaEmbed(box, spec);
  return box;
}
return {vegaEmbed,draw};
};

const _2 = (FileAttachment) => {
const rawData = FileAttachment("air_quality.csv").csv({typed: true})
return {rawData};
};

const _3 = (view,Inputs) => {
const selectedStation = view(
  Inputs.select(["Industrial Zone", "City Center", "Green Park"], {
    label: "Select Station:",
    value: "Industrial Zone"
  })
)
return {selectedStation};
};

const _4 = (view,Inputs) => {
const alertLimit = view(
  Inputs.range([30, 150], {
    label: "Alert Limit (PM2.5):",
    step: 1,
    value: 75
  })
)
return {alertLimit};
};

const _5 = (rawData,selectedStation,alertLimit) => {
const stationRows = rawData.filter(d => d.station === selectedStation)
const validStationRows = stationRows.filter(d => d.pm25 != null && !Number.isNaN(d.pm25))
const exceededDays = validStationRows.filter(d => d.pm25 > alertLimit)
const missingRows = stationRows.filter(d => d.pm25 == null || Number.isNaN(d.pm25))
return {stationRows,validStationRows,exceededDays,missingRows};
};

const _6 = async (selectedStation,alertLimit,validStationRows,display,draw) => {
const spec = {
  $schema: "https://vega.github.io/schema/vega-lite/v6.json",
  title: `Daily PM2.5 — ${selectedStation} (Limit: ${alertLimit})`,
  width: 650,
  height: 280,
  data: { values: validStationRows },
  layer: [
    {
      mark: { type: "line", point: true, color: "#1f77b4" },
      encoding: {
        x: { field: "date", type: "temporal", title: "Date" },
        y: { field: "pm25", type: "quantitative", title: "PM2.5" },
        tooltip: [
          { field: "date", type: "temporal", title: "Date" },
          { field: "pm25", type: "quantitative", title: "PM2.5" },
          { field: "temperature_c", type: "quantitative", title: "Temp (°C)" },
          { field: "wind_speed_kmh", type: "quantitative", title: "Wind (km/h)" }
        ]
      }
    },
    {
      mark: { type: "rule", color: "red", strokeDash: [6, 4], size: 2 },
      encoding: { y: { datum: alertLimit } }
    }
  ]
};

display(await draw(spec));
return {spec};
};

const _7 = (html,selectedStation,alertLimit,exceededDays,validStationRows) => {
return (
html`<div style="font-size: 1.15em; padding: 8px 12px; background: #fff3cd; border-left: 4px solid #d9534f; margin: 8px 0;">
  <strong>${selectedStation}</strong> exceeded the alert limit of <strong>${alertLimit}</strong> on <strong>${exceededDays.length}</strong> days (out of ${validStationRows.length} valid days).
</div>`
)
};

const _8 = (Inputs,exceededDays) => {
return (
Inputs.table(exceededDays, {
  columns: ["date", "station", "pm25", "temperature_c", "wind_speed_kmh"],
  header: {
    date: "Date",
    station: "Station",
    pm25: "PM2.5",
    temperature_c: "Temp (°C)",
    wind_speed_kmh: "Wind (km/h)"
  }
})
)
};

const _9 = (Inputs,missingRows) => {
return (
Inputs.table(missingRows, {
  columns: ["date", "station", "pm25", "temperature_c", "wind_speed_kmh"],
  header: {
    date: "Date",
    station: "Station",
    pm25: "PM2.5 (Missing)",
    temperature_c: "Temp (°C)",
    wind_speed_kmh: "Wind (km/h)"
  }
})
)
};

const _10 = (md) => {
return (
md`### Action Recommendation
**Industrial Zone** needs immediate intervention first, followed by **City Center**. Across the three-month period, Industrial Zone recorded the highest overall mean PM2.5 (**95.28** vs. 76.67 in City Center and 48.95 in Green Park), climbed steadily to a monthly average of **112.86** in October, and exceeded the 75 alert limit on the majority of monitored days. One key limitation of this dataset is that it is fictional practice data spanning only three months (August–October) from just three monitoring stations with 12 missing PM2.5 readings and no emission source breakdown (such as traffic volume or factory output) to pinpoint exact causes.`
)
};

export default function define(runtime) {
  const main = runtime.module();
  main.builtin("display", (_) => _);
  main.builtin("view", (_) => _.value);
  const files = [
    {name: "air_quality.csv", href: "./air_quality.csv", mimeType: "text/csv", lastModified: 1796293893945, size: 10633}
  ];
  main.builtin("FileAttachment", runtime.fileAttachments(files));
  main.define("cell 1", [], _1);
  main.define("vegaEmbed", ["cell 1"], (_) => _.vegaEmbed);
  main.define("draw", ["cell 1"], (_) => _.draw);
  main.define("cell 2", ["FileAttachment"], _2);
  main.define("rawData", ["cell 2"], (_) => _.rawData);
  main.define("cell 3", ["view","Inputs"], _3);
  main.define("selectedStation", ["cell 3"], (_) => _.selectedStation);
  main.define("cell 4", ["view","Inputs"], _4);
  main.define("alertLimit", ["cell 4"], (_) => _.alertLimit);
  main.define("cell 5", ["rawData","selectedStation","alertLimit"], _5);
  main.define("stationRows", ["cell 5"], (_) => _.stationRows);
  main.define("validStationRows", ["cell 5"], (_) => _.validStationRows);
  main.define("exceededDays", ["cell 5"], (_) => _.exceededDays);
  main.define("missingRows", ["cell 5"], (_) => _.missingRows);
  main.define("cell 6", ["selectedStation","alertLimit","validStationRows","display","draw"], _6);
  main.define("spec", ["cell 6"], (_) => _.spec);
  main.define("cell 7", ["html","selectedStation","alertLimit","exceededDays","validStationRows"], _7);
  main.define("cell 8", ["Inputs","exceededDays"], _8);
  main.define("cell 9", ["Inputs","missingRows"], _9);
  main.define("cell 10", ["md"], _10);
  return main;
}
