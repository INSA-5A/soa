package fr.insa.ms.commerce.repository;

import java.util.List;
import java.util.Optional;

import org.springframework.data.jdbc.repository.query.Query;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.Param;

import fr.insa.ms.commerce.model.Order;

public interface OrderRepository extends CrudRepository<Order, Long> {

	List<Order> findAllByOrderByIdAsc();

	@Query("SELECT id FROM purchase_order WHERE id = :id FOR UPDATE")
	Optional<Long> lockById(@Param("id") long id);

}
