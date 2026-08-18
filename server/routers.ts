import { COOKIE_NAME } from "@shared/const";
import { getOnlinePlayers } from "./mudBridge";
import { acceptBountyContract, acceptPartyBountyContract, claimBountyContract, claimPartyBountyContract, completeCharacterCreation, createParty, getBountyLeaderboard, getOrCreateCharacterProfile, getPartyState, joinParty, leaveParty, listBountyContracts, type BountyLeaderboardFilters } from "./db";
import { getSessionCookieOptions } from "./_core/cookies";
import { systemRouter } from "./_core/systemRouter";
import { protectedProcedure, publicProcedure, router } from "./_core/trpc";
import { z } from "zod";

export const appRouter = router({
  system: systemRouter,
  auth: router({
    me: publicProcedure.query(opts => opts.ctx.user),
    logout: publicProcedure.mutation(({ ctx }) => {
      const cookieOptions = getSessionCookieOptions(ctx.req);
      ctx.res.clearCookie(COOKIE_NAME, { ...cookieOptions, maxAge: -1 });
      return { success: true } as const;
    }),
  }),
  character: router({
    me: protectedProcedure.query(({ ctx }) => getOrCreateCharacterProfile(ctx.user)),
    completeCreation: protectedProcedure.input(z.object({ displayName: z.string().min(3).max(32), heritage: z.enum(["humano", "elfo", "anao", "orc", "halfling", "troll", "draconiano"]), vocation: z.enum(["mago", "clerigo", "ladrao", "guerreiro", "druida", "bardo", "ranger"]) })).mutation(({ ctx, input }) => completeCharacterCreation(ctx.user, input)),
  }),
  bounty: router({
    list: protectedProcedure.query(({ ctx }) => listBountyContracts(ctx.user.id)),
    accept: protectedProcedure.input(z.object({ contractId: z.number().int().positive() })).mutation(({ ctx, input }) => acceptBountyContract(ctx.user, input.contractId)),
    claim: protectedProcedure.input(z.object({ contractId: z.number().int().positive() })).mutation(({ ctx, input }) => claimBountyContract(ctx.user, input.contractId)),
    leaderboard: publicProcedure.input(z.object({
      heritage: z.enum(["humano", "elfo", "anao", "orc", "halfling", "troll", "draconiano"]).optional(),
      vocation: z.enum(["mago", "clerigo", "ladrao", "guerreiro", "druida", "bardo", "ranger"]).optional(),
      activity: z.enum(["all", "7d", "30d"]).optional(),
    }).optional()).query(({ input }) => getBountyLeaderboard(input as BountyLeaderboardFilters | undefined)),
  }),
  party: router({
    me: protectedProcedure.query(({ ctx }) => getPartyState(ctx.user.id, new Set(getOnlinePlayers().map(player => player.characterKey)))),
    create: protectedProcedure.mutation(({ ctx }) => createParty(ctx.user)),
    join: protectedProcedure.input(z.object({ joinCode: z.string().trim().regex(/^[A-Fa-f0-9]{8}$/, "Código de grupo inválido.") })).mutation(({ ctx, input }) => joinParty(ctx.user, input.joinCode)),
    leave: protectedProcedure.mutation(({ ctx }) => leaveParty(ctx.user)),
    acceptBounty: protectedProcedure.input(z.object({ contractId: z.number().int().positive() })).mutation(({ ctx, input }) => acceptPartyBountyContract(ctx.user, input.contractId)),
    claimBounty: protectedProcedure.input(z.object({ contractId: z.number().int().positive() })).mutation(({ ctx, input }) => claimPartyBountyContract(ctx.user, input.contractId)),
  }),
  world: router({
    presence: publicProcedure.query(() => ({ players: getOnlinePlayers() })),
  }),
});

export type AppRouter = typeof appRouter;
