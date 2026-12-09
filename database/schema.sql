
/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!40101 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;
DROP TABLE IF EXISTS `delivery_items`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `delivery_items` (
  `delivery_item_id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `delivery_id` bigint(20) unsigned NOT NULL,
  `material_id` bigint(20) unsigned NOT NULL,
  `quantity_received` decimal(14,3) NOT NULL,
  `unit_cost` decimal(14,2) DEFAULT NULL,
  `notes` text DEFAULT NULL,
  PRIMARY KEY (`delivery_item_id`),
  KEY `fk_delivery_items_delivery` (`delivery_id`),
  KEY `fk_delivery_items_material` (`material_id`),
  CONSTRAINT `fk_delivery_items_delivery` FOREIGN KEY (`delivery_id`) REFERENCES `raw_material_deliveries` (`delivery_id`),
  CONSTRAINT `fk_delivery_items_material` FOREIGN KEY (`material_id`) REFERENCES `raw_materials` (`material_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `finished_lot_batches`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `finished_lot_batches` (
  `lot_batch_id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `lot_id` bigint(20) unsigned NOT NULL,
  `batch_id` bigint(20) unsigned NOT NULL,
  `contributed_quantity` decimal(14,3) NOT NULL,
  `notes` text DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`lot_batch_id`),
  UNIQUE KEY `uq_finished_lot_batch` (`lot_id`,`batch_id`),
  KEY `fk_finished_lot_batches_batch` (`batch_id`),
  CONSTRAINT `fk_finished_lot_batches_batch` FOREIGN KEY (`batch_id`) REFERENCES `production_batches` (`batch_id`),
  CONSTRAINT `fk_finished_lot_batches_lot` FOREIGN KEY (`lot_id`) REFERENCES `finished_lots` (`lot_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `finished_lots`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `finished_lots` (
  `lot_id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `lot_code` varchar(60) NOT NULL,
  `product_id` bigint(20) unsigned NOT NULL,
  `production_date` date NOT NULL,
  `quantity_produced` decimal(14,3) NOT NULL,
  `unit` varchar(30) NOT NULL,
  `status` enum('DRAFT','COMPLETED','CANCELLED') NOT NULL DEFAULT 'DRAFT',
  `notes` text DEFAULT NULL,
  `recorded_by` bigint(20) unsigned DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  `updated_at` timestamp NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
  PRIMARY KEY (`lot_id`),
  UNIQUE KEY `lot_code` (`lot_code`),
  KEY `idx_finished_lot_product` (`product_id`),
  KEY `idx_finished_lot_date` (`production_date`),
  KEY `fk_finished_lot_user` (`recorded_by`),
  CONSTRAINT `fk_finished_lot_product` FOREIGN KEY (`product_id`) REFERENCES `products` (`product_id`),
  CONSTRAINT `fk_finished_lot_user` FOREIGN KEY (`recorded_by`) REFERENCES `users` (`user_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `material_allocations`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `material_allocations` (
  `allocation_id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `batch_id` bigint(20) unsigned NOT NULL,
  `delivery_item_id` bigint(20) unsigned NOT NULL,
  `allocated_quantity` decimal(14,3) NOT NULL,
  `allocated_at` datetime NOT NULL DEFAULT current_timestamp(),
  `notes` text DEFAULT NULL,
  `recorded_by` bigint(20) unsigned DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`allocation_id`),
  KEY `fk_allocation_batch` (`batch_id`),
  KEY `fk_allocation_delivery_item` (`delivery_item_id`),
  KEY `fk_allocation_user` (`recorded_by`),
  CONSTRAINT `fk_allocation_batch` FOREIGN KEY (`batch_id`) REFERENCES `production_batches` (`batch_id`),
  CONSTRAINT `fk_allocation_delivery_item` FOREIGN KEY (`delivery_item_id`) REFERENCES `delivery_items` (`delivery_item_id`),
  CONSTRAINT `fk_allocation_user` FOREIGN KEY (`recorded_by`) REFERENCES `users` (`user_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `material_stock_movements`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `material_stock_movements` (
  `movement_id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `delivery_item_id` bigint(20) unsigned NOT NULL,
  `movement_type` enum('RECEIPT','PRODUCTION_OUT','RETURN','ADJUSTMENT_IN','ADJUSTMENT_OUT') NOT NULL,
  `quantity` decimal(14,3) NOT NULL,
  `movement_date` datetime NOT NULL DEFAULT current_timestamp(),
  `reference_number` varchar(100) DEFAULT NULL,
  `notes` text DEFAULT NULL,
  `recorded_by` bigint(20) unsigned DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`movement_id`),
  KEY `fk_material_movement_delivery_item` (`delivery_item_id`),
  KEY `fk_material_movement_user` (`recorded_by`),
  CONSTRAINT `fk_material_movement_delivery_item` FOREIGN KEY (`delivery_item_id`) REFERENCES `delivery_items` (`delivery_item_id`),
  CONSTRAINT `fk_material_movement_user` FOREIGN KEY (`recorded_by`) REFERENCES `users` (`user_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `production_batches`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `production_batches` (
  `batch_id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `cycle_id` bigint(20) unsigned NOT NULL,
  `batch_number` int(10) unsigned NOT NULL,
  `batch_code` varchar(60) NOT NULL,
  `initial_weight_kg` decimal(14,3) NOT NULL DEFAULT 15.000,
  `current_stage` enum('SORTING','ROASTING','PEELING','GRINDING','MOLDING','PACKING','FINISHED') NOT NULL DEFAULT 'SORTING',
  `status` enum('PENDING','IN_PROGRESS','COMPLETED','CANCELLED') NOT NULL DEFAULT 'PENDING',
  `started_at` datetime DEFAULT NULL,
  `completed_at` datetime DEFAULT NULL,
  `notes` text DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  `updated_at` timestamp NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
  PRIMARY KEY (`batch_id`),
  UNIQUE KEY `uq_batch_cycle_number` (`cycle_id`,`batch_number`),
  UNIQUE KEY `uq_batch_cycle_code` (`cycle_id`,`batch_code`),
  CONSTRAINT `fk_batch_sorting_cycle` FOREIGN KEY (`cycle_id`) REFERENCES `sorting_cycles` (`cycle_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `production_stage_records`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `production_stage_records` (
  `stage_record_id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `batch_id` bigint(20) unsigned NOT NULL,
  `stage_id` bigint(20) unsigned NOT NULL,
  `processing_date` date NOT NULL,
  `input_weight_kg` decimal(14,3) DEFAULT NULL,
  `output_weight_kg` decimal(14,3) DEFAULT NULL,
  `status` enum('PENDING','IN_PROGRESS','COMPLETED') NOT NULL DEFAULT 'PENDING',
  `started_at` datetime DEFAULT NULL,
  `completed_at` datetime DEFAULT NULL,
  `notes` text DEFAULT NULL,
  `recorded_by` bigint(20) unsigned DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  `updated_at` timestamp NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
  PRIMARY KEY (`stage_record_id`),
  KEY `idx_stage_record_batch` (`batch_id`),
  KEY `idx_stage_record_stage` (`stage_id`),
  KEY `fk_stage_record_user` (`recorded_by`),
  CONSTRAINT `fk_stage_record_batch` FOREIGN KEY (`batch_id`) REFERENCES `production_batches` (`batch_id`),
  CONSTRAINT `fk_stage_record_stage` FOREIGN KEY (`stage_id`) REFERENCES `production_stages` (`stage_id`),
  CONSTRAINT `fk_stage_record_user` FOREIGN KEY (`recorded_by`) REFERENCES `users` (`user_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `production_stages`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `production_stages` (
  `stage_id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `stage_code` varchar(30) NOT NULL,
  `stage_name` varchar(100) NOT NULL,
  `stage_order` int(10) unsigned NOT NULL,
  `description` text DEFAULT NULL,
  `status` enum('ACTIVE','INACTIVE') NOT NULL DEFAULT 'ACTIVE',
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`stage_id`),
  UNIQUE KEY `stage_code` (`stage_code`),
  UNIQUE KEY `stage_order` (`stage_order`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `production_waste_records`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `production_waste_records` (
  `waste_id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `stage_record_id` bigint(20) unsigned NOT NULL,
  `waste_date` date NOT NULL,
  `waste_type` varchar(100) NOT NULL,
  `waste_quantity` decimal(14,3) NOT NULL,
  `unit` varchar(30) NOT NULL DEFAULT 'kg',
  `waste_reason` varchar(255) DEFAULT NULL,
  `notes` text DEFAULT NULL,
  `recorded_by` bigint(20) unsigned DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  `updated_at` timestamp NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
  PRIMARY KEY (`waste_id`),
  KEY `idx_waste_stage_record` (`stage_record_id`),
  KEY `idx_waste_date` (`waste_date`),
  KEY `fk_waste_user` (`recorded_by`),
  CONSTRAINT `fk_waste_stage_record` FOREIGN KEY (`stage_record_id`) REFERENCES `production_stage_records` (`stage_record_id`),
  CONSTRAINT `fk_waste_user` FOREIGN KEY (`recorded_by`) REFERENCES `users` (`user_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `products`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `products` (
  `product_id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `product_code` varchar(50) NOT NULL,
  `product_name` varchar(150) NOT NULL,
  `description` text DEFAULT NULL,
  `unit` varchar(30) NOT NULL,
  `selling_price` decimal(12,2) NOT NULL DEFAULT 0.00,
  `status` enum('ACTIVE','INACTIVE') NOT NULL DEFAULT 'ACTIVE',
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  `updated_at` timestamp NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
  PRIMARY KEY (`product_id`),
  UNIQUE KEY `product_code` (`product_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `raw_material_deliveries`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `raw_material_deliveries` (
  `delivery_id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `delivery_number` varchar(60) NOT NULL,
  `supplier_name` varchar(150) DEFAULT NULL,
  `delivery_date` date NOT NULL,
  `reference_number` varchar(100) DEFAULT NULL,
  `status` enum('DRAFT','RECEIVED','CANCELLED') NOT NULL DEFAULT 'DRAFT',
  `notes` text DEFAULT NULL,
  `recorded_by` bigint(20) unsigned DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  `updated_at` timestamp NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
  PRIMARY KEY (`delivery_id`),
  UNIQUE KEY `delivery_number` (`delivery_number`),
  KEY `fk_delivery_user` (`recorded_by`),
  CONSTRAINT `fk_delivery_user` FOREIGN KEY (`recorded_by`) REFERENCES `users` (`user_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `raw_materials`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `raw_materials` (
  `material_id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `material_code` varchar(50) NOT NULL,
  `material_name` varchar(150) NOT NULL,
  `description` text DEFAULT NULL,
  `unit` varchar(30) NOT NULL,
  `minimum_stock` decimal(14,3) NOT NULL DEFAULT 0.000,
  `status` enum('ACTIVE','INACTIVE') NOT NULL DEFAULT 'ACTIVE',
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  `updated_at` timestamp NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
  PRIMARY KEY (`material_id`),
  UNIQUE KEY `material_code` (`material_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `sorting_cycles`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `sorting_cycles` (
  `cycle_id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `cycle_code` varchar(60) NOT NULL,
  `production_year` smallint(5) unsigned NOT NULL,
  `cycle_sequence` int(10) unsigned NOT NULL,
  `start_batch_number` int(10) unsigned NOT NULL,
  `end_batch_number` int(10) unsigned NOT NULL,
  `total_batches` int(10) unsigned NOT NULL,
  `planned_weight_kg` decimal(14,3) NOT NULL,
  `sorting_date` date DEFAULT NULL,
  `status` enum('PLANNED','IN_PROGRESS','COMPLETED','CANCELLED') NOT NULL DEFAULT 'PLANNED',
  `notes` text DEFAULT NULL,
  `created_by` bigint(20) unsigned DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  `updated_at` timestamp NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
  PRIMARY KEY (`cycle_id`),
  UNIQUE KEY `uq_cycle_year_code` (`production_year`,`cycle_code`),
  UNIQUE KEY `uq_cycle_year_sequence` (`production_year`,`cycle_sequence`),
  KEY `fk_sorting_cycle_user` (`created_by`),
  CONSTRAINT `fk_sorting_cycle_user` FOREIGN KEY (`created_by`) REFERENCES `users` (`user_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `users`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `users` (
  `user_id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `full_name` varchar(150) NOT NULL,
  `username` varchar(100) NOT NULL,
  `email` varchar(150) NOT NULL,
  `password_hash` varchar(255) NOT NULL,
  `role` enum('ADMIN','PRODUCTION','INVENTORY','SALES') NOT NULL DEFAULT 'PRODUCTION',
  `status` enum('ACTIVE','INACTIVE') NOT NULL DEFAULT 'ACTIVE',
  `created_at` timestamp NOT NULL DEFAULT current_timestamp(),
  `updated_at` timestamp NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `username` (`username`),
  UNIQUE KEY `email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;


/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!40101 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

LOCK TABLES `production_stages` WRITE;
/*!40000 ALTER TABLE `production_stages` DISABLE KEYS */;
INSERT INTO `production_stages` VALUES (1,'SORTING','Sorting',1,'Sorting and inspecting cacao beans.','ACTIVE','2026-10-19 04:01:24'),(2,'ROASTING','Roasting',2,'Roasting the sorted cacao beans.','ACTIVE','2026-10-19 04:01:24'),(3,'PEELING','Peeling',3,'Removing shells from roasted cacao beans.','ACTIVE','2026-10-19 04:01:24'),(4,'GRINDING','Grinding',4,'Grinding cacao nibs into chocolate liquor or paste.','ACTIVE','2026-10-19 04:01:24'),(5,'MOLDING','Molding',5,'Forming the processed chocolate into molds.','ACTIVE','2026-10-19 04:01:24'),(6,'PACKING','Packing',6,'Packing the finished chocolate products.','ACTIVE','2026-10-19 04:01:24');
/*!40000 ALTER TABLE `production_stages` ENABLE KEYS */;
UNLOCK TABLES;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

