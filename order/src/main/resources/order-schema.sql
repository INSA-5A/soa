CREATE TABLE IF NOT EXISTS purchase_order (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    client_id BIGINT NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS ordered_product (
    order_id BIGINT NOT NULL,
    product_position INTEGER NOT NULL,
    id_product BIGINT NOT NULL,
    desired_number INTEGER NOT NULL,
    fulfilled_number INTEGER NOT NULL,
    PRIMARY KEY (order_id, product_position),
    FOREIGN KEY (order_id) REFERENCES purchase_order(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS pending_stock_return (
    id CHAR(36) PRIMARY KEY,
    article_id BIGINT NOT NULL,
    quantity BIGINT NOT NULL CHECK (quantity > 0)
) ENGINE=InnoDB;
