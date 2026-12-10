// Stage 2 · run in mongosh:  load("03_queries.js")
// Every expected value was predicted from the raw file with grep first.

db = db.getSiblingDB("catalog");

print("documents:", db.electronics.countDocuments());               // 438

// Index on type, then prove it is USED, not just that it exists
db.electronics.createIndex({ type: 1 });                              // "type_1"
printjson(db.electronics.getIndexes());                               // _id_ + type_1
const s = db.electronics.find({ type: "television" }).explain("executionStats");
print("televisions: keys", s.executionStats.totalKeysExamined,
      "docs", s.executionStats.totalDocsExamined,                     // 25 instead of 438
      "returned", s.executionStats.nReturned);

// Count laptops
print("laptops:", db.electronics.countDocuments({ type: "laptop" }));                       // 389

// Reconciliation: counts for every type must add up to 438
printjson(db.electronics.aggregate([
  { $group: { _id: "$type", type_count: { $sum: 1 } } },
  { $sort: { type_count: -1 } }
]).toArray());                                                         // laptop 389 · television 25 · smart phone 24

// Smart phones with a 6-inch screen ("screen size" has a space: always quote it)
print("6-inch phones:", db.electronics.countDocuments({ type: "smart phone", "screen size": 6 }));   // 8

// Average screen size of smart phones
printjson(db.electronics.aggregate([
  { $match: { type: "smart phone" } },
  { $group: { _id: "$type", average_size: { $avg: "$screen size" } } }
]).toArray());                                                         // average_size: 6
