package fr.insa.ms.commerce.controller;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.http.HttpStatus;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;
import org.springframework.web.server.ResponseStatusException;

import com.fasterxml.jackson.annotation.JsonAlias;

import fr.insa.ms.commerce.model.Order;
import fr.insa.ms.commerce.model.Order.OrderedProduct;
import fr.insa.ms.commerce.repository.OrderRepository;
import fr.insa.ms.commerce.service.OrderStockReturns;
import fr.insa.ms.commerce.service.OrderStockReturns.StockReturn;

@RestController
@RequestMapping("/order")
public class OrderResource {

	private final RestClient restClient;
	private final OrderRepository orderRepository;
	private final TransactionTemplate transactions;
	private final OrderStockReturns stockReturns;

	public OrderResource(OrderRepository orderRepository, @LoadBalanced RestClient.Builder restClientBuilder,
			TransactionTemplate transactions, OrderStockReturns stockReturns) {
		this.orderRepository = orderRepository;
		this.restClient = restClientBuilder.build();
		this.transactions = transactions;
		this.stockReturns = stockReturns;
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

	@PutMapping("/{id}")
	public Order modifyOrder(@RequestBody OrderInformations orderInformations, @PathVariable long id) {
		Order order = orderInformations.toOrder(id);
		OrderUpdate update = transactions.execute(status -> {
			Order previous = orderRepository.lockById(id).flatMap(orderRepository::findById).orElse(null);
			if (previous == null) {
				return new OrderUpdate(order, List.of());
			}
			Map<Long, Long> returnedQuantities = preserveFulfilledQuantities(previous, order);
			Order updated = orderRepository.save(order);
			return new OrderUpdate(updated, stockReturns.enqueue(returnedQuantities));
		});
		stockReturns.deliver(update.returns());
		return update.order();
	}

	private Map<Long, Long> preserveFulfilledQuantities(Order previous, Order updated) {
		Map<Long, Long> remaining = new LinkedHashMap<>();
		for (OrderedProduct product : previous.getOrderedProducts()) {
			remaining.merge(product.getIdProduct(), (long) Math.max(0, product.getFulfilledNumber()), Long::sum);
		}
		for (OrderedProduct product : updated.getOrderedProducts()) {
			int desired = product.getDesiredNumber();
			if (desired < 0) {
				throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "La quantité demandée doit être positive ou nulle");
			}
			long articleId = product.getIdProduct();
			long fulfilled = remaining.getOrDefault(articleId, 0L);
			int retained = (int) Math.min(fulfilled, desired);
			product.setFulfilledNumber(retained);
			remaining.put(articleId, fulfilled - retained);
		}
		remaining.values().removeIf(quantity -> quantity == 0);
		return remaining;
	}

	private record OrderUpdate(Order order, List<StockReturn> returns) {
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
