import { COOKIE_NAME } from "@shared/const";
import { getOnlinePlayers } from "./mudBridge";
import { acceptBountyContract, claimBountyContract, completeCharacterCreation, getBountyLeaderboard, getOrCreateCharacterProfile, listBountyContracts, type BountyLeaderboardFilters } from "./db";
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
    completeCreation: protectedProcedure.input(z.object({ displayName: z.string().min(3).max(32), heritage: z.string(), vocation: z.string() })).mutation(({ ctx, input }) => completeCharacterCreation(ctx.user, input)),
  }),
  bounty: router({
    list: protectedProcedure.query(({ ctx }) => listBountyContracts(ctx.user.id)),
    accept: protectedProcedure.input(z.object({ contractId: z.number().int().positive() })).mutation(({ ctx, input }) => acceptBountyContract(ctx.user, input.contractId)),
    claim: protectedProcedure.input(z.object({ contractId: z.number().int().positive() })).mutation(({ ctx, input }) => claimBountyContract(ctx.user, input.contractId)),
    leaderboard: publicProcedure.input(z.object({
      heritage: z.enum(["auren", "silvano", "ferrum", "nix"]).optional(),
      vocation: z.enum(["wanderer", "vanguard", "arcanist", "pathfinder", "sentinel"]).optional(),
      activity: z.enum(["all", "7d", "30d"]).optional(),
    }).optional()).query(({ input }) => getBountyLeaderboard(input as BountyLeaderboardFilters | undefined)),
  }),
  world: router({
    presence: publicProcedure.query(() => ({ players: getOnlinePlayers() })),
  }),
});

export type AppRouter = typeof appRouter;
