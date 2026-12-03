window.CLIENTBENCH = {
  methodVersion: "0.1 (draft)",
  updated: null,

  scenes: [
    { id: "overworld-flight", name: "Overworld flight", description: "Scripted camera flight over pregenerated terrain at 16 chunks. Mostly measures chunk rendering." },
    { id: "village-entities", name: "Village and entities", description: "Slow pass through a village with a fixed set of villagers and mobs. Measures entity and block-entity rendering." },
    { id: "low-end-default", name: "Low-end default", description: "8 chunks, default settings, short flight. The scene most players' real experience looks like." }
  ],

  hardware: [
    { id: "real-igpu", name: "Integrated graphics (real hardware)", kind: "real" },
    { id: "real-midrange", name: "Mid-range desktop (real hardware)", kind: "real" },
    { id: "real-highend", name: "High-end desktop (real hardware)", kind: "real" }
  ],

  results: []
};
