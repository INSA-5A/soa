package fr.insa.ms.commerce;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import fr.insa.ms.commerce.controller.OrderResource;
import fr.insa.ms.commerce.controller.OrderResource.OrderInformations;
import fr.insa.ms.commerce.controller.OrderResource.OrderInformations.OrderedProductInformations;
import fr.insa.ms.commerce.model.Order;
import fr.insa.ms.commerce.model.Order.OrderedProduct;
import fr.insa.ms.commerce.repository.OrderRepository;
import fr.insa.ms.commerce.service.OrderStockReturns;

@SpringBootTest
@ActiveProfiles("test")
class OrderApplicationTests {

	@Autowired
	private OrderRepository orders;

	@Autowired
	private OrderResource resource;

	@MockitoBean
	private OrderStockReturns stockReturns;

	@Test
	void contextLoads() {
	}

	@Test
	void keepsFulfilledQuantitiesAndReturnsOnlyTheSurplus() {
		Order previous = orders.save(new Order(null, 1, List.of(
				new OrderedProduct(7, 4, 3),
				new OrderedProduct(7, 2, 2),
				new OrderedProduct(8, 3, 3),
				new OrderedProduct(9, 3, 0))));
		var details = new OrderInformations();
		details.setClientID(1);
		details.setOrderedProducts(new OrderedProductInformations[] { product(7, 2), product(10, 4) });

		Order updated = resource.modifyOrder(details, previous.getId());

		assertThat(updated.getOrderedProducts()).extracting(OrderedProduct::getFulfilledNumber)
				.containsExactly(2, 0);
		assertThat(orders.findById(previous.getId()).orElseThrow().getOrderedProducts())
				.extracting(OrderedProduct::getFulfilledNumber).containsExactly(2, 0);
		verify(stockReturns).enqueue(Map.of(7L, 3L, 8L, 3L));

		resource.modifyOrder(details, previous.getId());
		verify(stockReturns).enqueue(Map.of());
	}

	private OrderedProductInformations product(long id, int quantity) {
		var product = new OrderedProductInformations();
		product.setProductID(id);
		product.setDesiredNumber(quantity);
		return product;
	}

}
