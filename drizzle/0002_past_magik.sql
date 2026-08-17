CREATE TABLE `bountyClaims` (
	`id` int AUTO_INCREMENT NOT NULL,
	`contractId` int NOT NULL,
	`userId` int NOT NULL,
	`status` enum('accepted','claimed') NOT NULL DEFAULT 'accepted',
	`proofId` varchar(96),
	`acceptedAt` timestamp NOT NULL DEFAULT (now()),
	`claimedAt` timestamp,
	CONSTRAINT `bountyClaims_id` PRIMARY KEY(`id`),
	CONSTRAINT `bountyClaim_user_contract_unique` UNIQUE(`userId`,`contractId`)
);
--> statement-breakpoint
CREATE TABLE `bountyContracts` (
	`id` int AUTO_INCREMENT NOT NULL,
	`slug` varchar(64) NOT NULL,
	`title` varchar(120) NOT NULL,
	`description` text NOT NULL,
	`targetRank` int NOT NULL,
	`rewardCopper` int NOT NULL,
	`rewardPoints` int NOT NULL,
	`status` enum('active','retired') NOT NULL DEFAULT 'active',
	`createdAt` timestamp NOT NULL DEFAULT (now()),
	CONSTRAINT `bountyContracts_id` PRIMARY KEY(`id`),
	CONSTRAINT `bountyContracts_slug_unique` UNIQUE(`slug`)
);
--> statement-breakpoint
ALTER TABLE `characterProfiles` ADD `heritage` varchar(32) DEFAULT 'auren' NOT NULL;--> statement-breakpoint
ALTER TABLE `characterProfiles` ADD `vocation` varchar(32) DEFAULT 'wanderer' NOT NULL;--> statement-breakpoint
ALTER TABLE `characterProfiles` ADD `creationComplete` int DEFAULT 0 NOT NULL;--> statement-breakpoint
ALTER TABLE `characterProfiles` ADD `bountyPoints` int DEFAULT 0 NOT NULL;--> statement-breakpoint
ALTER TABLE `characterProfiles` ADD `bountiesClaimed` int DEFAULT 0 NOT NULL;--> statement-breakpoint
ALTER TABLE `bountyClaims` ADD CONSTRAINT `bountyClaims_contractId_bountyContracts_id_fk` FOREIGN KEY (`contractId`) REFERENCES `bountyContracts`(`id`) ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE `bountyClaims` ADD CONSTRAINT `bountyClaims_userId_users_id_fk` FOREIGN KEY (`userId`) REFERENCES `users`(`id`) ON DELETE no action ON UPDATE no action;