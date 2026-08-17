CREATE TABLE `parties` (
	`id` int AUTO_INCREMENT NOT NULL,
	`joinCode` varchar(12) NOT NULL,
	`leaderUserId` int NOT NULL,
	`status` enum('active','dissolved') NOT NULL DEFAULT 'active',
	`createdAt` timestamp NOT NULL DEFAULT (now()),
	`updatedAt` timestamp NOT NULL DEFAULT (now()) ON UPDATE CURRENT_TIMESTAMP,
	CONSTRAINT `parties_id` PRIMARY KEY(`id`),
	CONSTRAINT `parties_joinCode_unique` UNIQUE(`joinCode`)
);
--> statement-breakpoint
CREATE TABLE `partyBountyClaims` (
	`id` int AUTO_INCREMENT NOT NULL,
	`partyId` int NOT NULL,
	`contractId` int NOT NULL,
	`acceptedByUserId` int NOT NULL,
	`status` enum('accepted','claiming','claimed') NOT NULL DEFAULT 'accepted',
	`proofId` varchar(96),
	`acceptedAt` timestamp NOT NULL DEFAULT (now()),
	`claimedAt` timestamp,
	CONSTRAINT `partyBountyClaims_id` PRIMARY KEY(`id`),
	CONSTRAINT `partyBounty_party_contract_unique` UNIQUE(`partyId`,`contractId`)
);
--> statement-breakpoint
CREATE TABLE `partyMembers` (
	`id` int AUTO_INCREMENT NOT NULL,
	`partyId` int NOT NULL,
	`userId` int NOT NULL,
	`role` enum('leader','member') NOT NULL DEFAULT 'member',
	`joinedAt` timestamp NOT NULL DEFAULT (now()),
	CONSTRAINT `partyMembers_id` PRIMARY KEY(`id`),
	CONSTRAINT `partyMember_user_unique` UNIQUE(`userId`),
	CONSTRAINT `partyMember_party_user_unique` UNIQUE(`partyId`,`userId`)
);
--> statement-breakpoint
ALTER TABLE `parties` ADD CONSTRAINT `parties_leaderUserId_users_id_fk` FOREIGN KEY (`leaderUserId`) REFERENCES `users`(`id`) ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE `partyBountyClaims` ADD CONSTRAINT `partyBountyClaims_partyId_parties_id_fk` FOREIGN KEY (`partyId`) REFERENCES `parties`(`id`) ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE `partyBountyClaims` ADD CONSTRAINT `partyBountyClaims_contractId_bountyContracts_id_fk` FOREIGN KEY (`contractId`) REFERENCES `bountyContracts`(`id`) ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE `partyBountyClaims` ADD CONSTRAINT `partyBountyClaims_acceptedByUserId_users_id_fk` FOREIGN KEY (`acceptedByUserId`) REFERENCES `users`(`id`) ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE `partyMembers` ADD CONSTRAINT `partyMembers_partyId_parties_id_fk` FOREIGN KEY (`partyId`) REFERENCES `parties`(`id`) ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE `partyMembers` ADD CONSTRAINT `partyMembers_userId_users_id_fk` FOREIGN KEY (`userId`) REFERENCES `users`(`id`) ON DELETE no action ON UPDATE no action;