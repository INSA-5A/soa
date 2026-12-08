package fr.insa.ms.commerce.service;

import java.net.http.HttpClient;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.dao.DataAccessException;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

@Service
public class OrderStockReturns {

	private static final Logger LOGGER = LoggerFactory.getLogger(OrderStockReturns.class);

	private final JdbcClient jdbc;
	private final RestClient restClient;

	public OrderStockReturns(JdbcClient jdbc, @LoadBalanced RestClient.Builder restClientBuilder) {
		this.jdbc = jdbc;
		HttpClient httpClient = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(2)).build();
		JdkClientHttpRequestFactory requestFactory = new JdkClientHttpRequestFactory(httpClient);
		requestFactory.setReadTimeout(Duration.ofSeconds(3));
		this.restClient = restClientBuilder.clone().requestFactory(requestFactory).build();
	}

	public List<StockReturn> enqueue(Map<Long, Long> quantities) {
		List<StockReturn> returns = new ArrayList<>();
		quantities.forEach((articleId, quantity) -> {
			StockReturn stockReturn = new StockReturn(UUID.randomUUID(), articleId, quantity);
			jdbc.sql("INSERT INTO pending_stock_return (id, article_id, quantity) VALUES (?, ?, ?)")
					.params(stockReturn.id().toString(), articleId, quantity)
					.update();
			returns.add(stockReturn);
		});
		return returns;
	}

	public void deliver(List<StockReturn> returns) {
		for (StockReturn stockReturn : returns) {
			try {
				restClient.put()
						.uri("http://article/article/{id}/stock/returns/{returnId}",
								stockReturn.articleId(), stockReturn.id())
						.contentType(MediaType.APPLICATION_JSON)
						.body(stockReturn.quantity())
						.retrieve()
						.toBodilessEntity();
				jdbc.sql("DELETE FROM pending_stock_return WHERE id = ?").param(stockReturn.id().toString()).update();
			} catch (RestClientException | DataAccessException exception) {
				LOGGER.warn("Stock return {} for article {} is pending: {}",
						stockReturn.id(), stockReturn.articleId(), exception.getMessage());
			}
		}
	}

	@Scheduled(fixedDelay = 5000)
	void retryPendingReturns() {
		List<StockReturn> returns = jdbc.sql("SELECT id, article_id, quantity FROM pending_stock_return")
				.query((row, index) -> new StockReturn(
						UUID.fromString(row.getString("id")), row.getLong("article_id"), row.getLong("quantity")))
				.list();
		deliver(returns);
	}

	public record StockReturn(UUID id, long articleId, long quantity) {
	}

}
