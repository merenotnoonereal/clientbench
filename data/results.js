window.CLIENTBENCH = {
  methodVersion: "0.1 (draft)",
  updated: null,

  scenes: [
    { id: "terrain-flight", name: "Terrain flight", description: "Flying over pregenerated terrain at 20 blocks per second. Mostly measures chunk rendering." },
    { id: "terrain-walk", name: "Terrain walk", description: "Walking along the surface at 10 blocks per second. Terrain close up." },
    { id: "standing-still", name: "Standing still", description: "No camera movement. A baseline." },
    { id: "sky", name: "Sky", description: "Hovering at y=1000. The fixed cost of everything that isn't terrain." },
    { id: "crowd", name: "Crowd", description: "100 armored zombies and 100 armor stands, all named, in front of the camera." },
    { id: "npc", name: "NPC", description: "100 armored player-model mannequins and 100 armor stands, like a server lobby." },
    { id: "entity-stress", name: "Entity stress", description: "A fixed timeline of entity scenes." },
    { id: "particles", name: "Particles", description: "Several particle types every tick, in front of a fixed camera." }
  ],

  hardware: [
    { id: "real-igpu", name: "Integrated graphics (real hardware)", kind: "real" },
    { id: "real-midrange", name: "Mid-range desktop (real hardware)", kind: "real" },
    { id: "real-highend", name: "High-end desktop (real hardware)", kind: "real" }
  ],

  results: []
};
