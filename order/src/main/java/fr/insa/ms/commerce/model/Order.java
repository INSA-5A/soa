package fr.insa.ms.commerce.model;

import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Column;
import org.springframework.data.relational.core.mapping.MappedCollection;
import org.springframework.data.relational.core.mapping.Table;

@Table("purchase_order")
public class Order {

	@Id
	@Column("id")
	private final Long id;
	@Column("client_id")
	private long clientId;
	@MappedCollection(idColumn = "order_id", keyColumn = "product_position")
	private final List<OrderedProduct> orderedProducts;

	public Order(Long id, long clientId, List<OrderedProduct> orderedProducts) {
		super();
		this.id = id;
		this.clientId = clientId;
		this.orderedProducts = orderedProducts;
	}

	public Long getId() {
		return id;
	}

	public long getClientId() {
		return clientId;
	}

	public void setClientId(long clientId) {
		this.clientId = clientId;
	}

	public List<OrderedProduct> getOrderedProducts() {
		return orderedProducts;
	}

	@Table("ordered_product")
	public static class OrderedProduct {

		@Column("id_product")
		private final long idProduct;
		@Column("desired_number")
		private final int desiredNumber;
		@Column("fulfilled_number")
		private int fulfilledNumber;

		public OrderedProduct(long idProduct, int desiredNumber, int fulfilledNumber) {
			super();
			this.idProduct = idProduct;
			this.desiredNumber = desiredNumber;
			this.fulfilledNumber = fulfilledNumber;
		}

		public long getIdProduct() {
			return idProduct;
		}

		public int getDesiredNumber() {
			return desiredNumber;
		}

		public int getFulfilledNumber() {
			return fulfilledNumber;
		}

		public void setFulfilledNumber(int fulfilledNumber) {
			this.fulfilledNumber = fulfilledNumber;
		}

	}

}
