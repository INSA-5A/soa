CREATE TABLE IF NOT EXISTS article (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    nom TEXT,
    stock BIGINT NOT NULL DEFAULT 0 CHECK (stock >= 0)
) ENGINE=InnoDB DEFAULT CHARACTER SET=utf8mb4;

CREATE TABLE IF NOT EXISTS article_stock_return (
    article_id BIGINT NOT NULL,
    return_id CHAR(36) NOT NULL,
    quantity BIGINT NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (article_id, return_id)
) ENGINE=InnoDB;
