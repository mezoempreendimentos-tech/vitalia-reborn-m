import { int, mysqlEnum, mysqlTable, text, timestamp, uniqueIndex, varchar } from "drizzle-orm/mysql-core";

export const users = mysqlTable("users", {
  id: int("id").autoincrement().primaryKey(),
  openId: varchar("openId", { length: 64 }).notNull().unique(),
  name: text("name"),
  email: varchar("email", { length: 320 }),
  loginMethod: varchar("loginMethod", { length: 64 }),
  role: mysqlEnum("role", ["user", "admin"]).default("user").notNull(),
  createdAt: timestamp("createdAt").defaultNow().notNull(),
  updatedAt: timestamp("updatedAt").defaultNow().onUpdateNow().notNull(),
  lastSignedIn: timestamp("lastSignedIn").defaultNow().notNull(),
});

export const characterProfiles = mysqlTable("characterProfiles", {
  id: int("id").autoincrement().primaryKey(),
  userId: int("userId").notNull().unique().references(() => users.id),
  characterKey: varchar("characterKey", { length: 64 }).notNull().unique(),
  displayName: varchar("displayName", { length: 80 }).notNull(),
  lastRoom: varchar("lastRoom", { length: 32 }).default("R010101010001").notNull(),
  heritage: varchar("heritage", { length: 32 }).default("auren").notNull(),
  vocation: varchar("vocation", { length: 32 }).default("wanderer").notNull(),
  creationComplete: int("creationComplete").default(0).notNull(),
  bountyPoints: int("bountyPoints").default(0).notNull(),
  bountiesClaimed: int("bountiesClaimed").default(0).notNull(),
  createdAt: timestamp("createdAt").defaultNow().notNull(),
  updatedAt: timestamp("updatedAt").defaultNow().onUpdateNow().notNull(),
});

export const bountyContracts = mysqlTable("bountyContracts", {
  id: int("id").autoincrement().primaryKey(),
  slug: varchar("slug", { length: 64 }).notNull().unique(),
  title: varchar("title", { length: 120 }).notNull(),
  description: text("description").notNull(),
  targetRank: int("targetRank").notNull(),
  rewardCopper: int("rewardCopper").notNull(),
  rewardPoints: int("rewardPoints").notNull(),
  status: mysqlEnum("status", ["active", "retired"]).default("active").notNull(),
  createdAt: timestamp("createdAt").defaultNow().notNull(),
});

export const bountyClaims = mysqlTable("bountyClaims", {
  id: int("id").autoincrement().primaryKey(),
  contractId: int("contractId").notNull().references(() => bountyContracts.id),
  userId: int("userId").notNull().references(() => users.id),
  status: mysqlEnum("status", ["accepted", "claimed"]).default("accepted").notNull(),
  proofId: varchar("proofId", { length: 96 }),
  acceptedAt: timestamp("acceptedAt").defaultNow().notNull(),
  claimedAt: timestamp("claimedAt"),
}, table => [uniqueIndex("bountyClaim_user_contract_unique").on(table.userId, table.contractId)]);

export const parties = mysqlTable("parties", {
  id: int("id").autoincrement().primaryKey(),
  joinCode: varchar("joinCode", { length: 12 }).notNull().unique(),
  leaderUserId: int("leaderUserId").notNull().references(() => users.id),
  status: mysqlEnum("status", ["active", "dissolved"]).default("active").notNull(),
  memberCount: int("memberCount").default(1).notNull(),
  createdAt: timestamp("createdAt").defaultNow().notNull(),
  updatedAt: timestamp("updatedAt").defaultNow().onUpdateNow().notNull(),
});

export const partyMembers = mysqlTable("partyMembers", {
  id: int("id").autoincrement().primaryKey(),
  partyId: int("partyId").notNull().references(() => parties.id),
  userId: int("userId").notNull().references(() => users.id),
  role: mysqlEnum("role", ["leader", "member"]).default("member").notNull(),
  joinedAt: timestamp("joinedAt").defaultNow().notNull(),
}, table => [
  uniqueIndex("partyMember_user_unique").on(table.userId),
  uniqueIndex("partyMember_party_user_unique").on(table.partyId, table.userId),
]);

export const partyBountyClaims = mysqlTable("partyBountyClaims", {
  id: int("id").autoincrement().primaryKey(),
  partyId: int("partyId").notNull().references(() => parties.id),
  contractId: int("contractId").notNull().references(() => bountyContracts.id),
  acceptedByUserId: int("acceptedByUserId").notNull().references(() => users.id),
  status: mysqlEnum("status", ["accepted", "claiming", "claimed"]).default("accepted").notNull(),
  proofId: varchar("proofId", { length: 96 }),
  acceptedAt: timestamp("acceptedAt").defaultNow().notNull(),
  claimedAt: timestamp("claimedAt"),
}, table => [uniqueIndex("partyBounty_party_contract_unique").on(table.partyId, table.contractId)]);

export type User = typeof users.$inferSelect;
export type InsertUser = typeof users.$inferInsert;
export type CharacterProfile = typeof characterProfiles.$inferSelect;
export type BountyContract = typeof bountyContracts.$inferSelect;
export type InsertBountyContract = typeof bountyContracts.$inferInsert;
export type BountyClaim = typeof bountyClaims.$inferSelect;
export type InsertBountyClaim = typeof bountyClaims.$inferInsert;
export type Party = typeof parties.$inferSelect;
export type InsertParty = typeof parties.$inferInsert;
export type PartyMember = typeof partyMembers.$inferSelect;
export type InsertPartyMember = typeof partyMembers.$inferInsert;
export type PartyBountyClaim = typeof partyBountyClaims.$inferSelect;
export type InsertPartyBountyClaim = typeof partyBountyClaims.$inferInsert;
