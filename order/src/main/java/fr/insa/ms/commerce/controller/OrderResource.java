package fr.insa.ms.commerce.controller;

import java.util.ArrayList;
import java.util.List;

import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;

import com.fasterxml.jackson.annotation.JsonAlias;

import fr.insa.ms.commerce.model.Order;
import fr.insa.ms.commerce.model.Order.OrderedProduct;
import fr.insa.ms.commerce.repository.OrderRepository;

@RestController
@RequestMapping("/order")
public class OrderResource {

	private final RestClient restClient;
	private final OrderRepository orderRepository;

	public OrderResource(OrderRepository orderRepository, @LoadBalanced RestClient.Builder restClientBuilder) {
		this.orderRepository = orderRepository;
		this.restClient = restClientBuilder.build();
	}

	@GetMapping
	public List<Order> getPendingOrders() {
		return orderRepository.findAllByOrderByIdAsc().stream()
				.filter(this::isPending)
				.toList();
	}

	private boolean isPending(Order order) {
		return order.getOrderedProducts().stream().anyMatch(product ->
				product.getDesiredNumber() != product.getFulfilledNumber());
	}

	@GetMapping("/{id}")
	public Order getOrder(@PathVariable long id) {
		return orderRepository.findById(id).orElse(null);
	}

	@PostMapping
	public Order createOrder(@RequestBody OrderInformations orderInformations) {
		Boolean clientExists = restClient.get()
				.uri("http://client/client/exists/{id}", orderInformations.getClientID())
				.retrieve()
				.body(Boolean.class);
		if (!Boolean.TRUE.equals(clientExists)) {
			return null;
		}
		return orderRepository.save(orderInformations.toOrder(null));
	}

	@Transactional
	@PutMapping("/{id}")
	public Order modifyOrder(@RequestBody OrderInformations orderInformations, @PathVariable long id) {
		Order order = orderInformations.toOrder(id);
		if (orderRepository.lockById(id).isPresent()) {
			return orderRepository.save(order);
		}
		return order;
	}
	
	@Transactional
	@PutMapping("/{id}/{productID}/{value}")
	public Order modifyOrder(@PathVariable long id, @PathVariable long productID, @PathVariable int value) {
		Order order = orderRepository.lockById(id).flatMap(orderRepository::findById).orElse(null);
		if (order == null) {
			return null;
		}
		for (OrderedProduct orderedProduct : order.getOrderedProducts()) {
			if (orderedProduct.getIdProduct() == productID) {
				orderedProduct.setFulfilledNumber(Math.min(value, orderedProduct.getDesiredNumber()));
				break;
			}
		}
		return orderRepository.save(order);
	}

	@Transactional
	@DeleteMapping("/{id}")
	public String modifyOrder(@PathVariable long id) {
		Order order = orderRepository.lockById(id).flatMap(orderRepository::findById).orElse(null);
		if (order == null) {
			return "Commande inexistante";
		}
		if (isPending(order)) {
			orderRepository.deleteById(id);
			return "Commande supprimée";
		}
		return "Commande déjà expédiée";
	}

	public static class OrderInformations {

		private long clientID;
		private OrderedProductInformations[] orderedProductsInfo;

		public long getClientID() {
			return clientID;
		}

		public void setClientID(long clientID) {
			this.clientID = clientID;
		}

		public OrderedProductInformations[] getOrderedProducts() {
			return orderedProductsInfo;
		}

		public void setOrderedProducts(OrderedProductInformations[] orderedProductsInfo) {
			this.orderedProductsInfo = orderedProductsInfo;
		}

		public Order toOrder(Long id) {
			List<OrderedProduct> orderedProducts = new ArrayList<>(orderedProductsInfo.length);
			for (OrderedProductInformations product : orderedProductsInfo) {
				orderedProducts.add(product.toOrderedProduct());
			}
			return new Order(id, clientID, orderedProducts);
		}

		public static class OrderedProductInformations {

			private long productID;
			private int desiredNumber;

			public long getProductID() {
				return productID;
			}

			@JsonAlias("idProduct")
			public void setProductID(long productID) {
				this.productID = productID;
			}

			public int getDesiredNumber() {
				return desiredNumber;
			}

			public void setDesiredNumber(int desiredNumber) {
				this.desiredNumber = desiredNumber;
			}
			
			public OrderedProduct toOrderedProduct() {
				return new OrderedProduct(productID, desiredNumber, 0);
			}

		}

	}

}
