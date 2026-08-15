CREATE TABLE `characterProfiles` (
	`id` int AUTO_INCREMENT NOT NULL,
	`userId` int NOT NULL,
	`characterKey` varchar(64) NOT NULL,
	`displayName` varchar(80) NOT NULL,
	`lastRoom` varchar(32) NOT NULL DEFAULT 'R010101010001',
	`createdAt` timestamp NOT NULL DEFAULT (now()),
	`updatedAt` timestamp NOT NULL DEFAULT (now()) ON UPDATE CURRENT_TIMESTAMP,
	CONSTRAINT `characterProfiles_id` PRIMARY KEY(`id`),
	CONSTRAINT `characterProfiles_userId_unique` UNIQUE(`userId`),
	CONSTRAINT `characterProfiles_characterKey_unique` UNIQUE(`characterKey`)
);
--> statement-breakpoint
ALTER TABLE `characterProfiles` ADD CONSTRAINT `characterProfiles_userId_users_id_fk` FOREIGN KEY (`userId`) REFERENCES `users`(`id`) ON DELETE no action ON UPDATE no action;