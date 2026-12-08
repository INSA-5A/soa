package fr.insa.ms.commerce.repository;

import java.util.Optional;

import org.springframework.data.jdbc.repository.query.Modifying;
import org.springframework.data.jdbc.repository.query.Query;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.Param;

import fr.insa.ms.commerce.model.Article;

public interface ArticleRepository extends CrudRepository<Article, Long> {

	@Modifying
	@Query("UPDATE article SET nom = COALESCE(:nom, nom), stock = COALESCE(:stock, stock) WHERE id = :id")
	void updateDetails(@Param("id") long id, @Param("nom") String nom, @Param("stock") Long stock);

	@Query("SELECT id FROM article WHERE id = :id FOR UPDATE")
	Optional<Long> lockById(@Param("id") long id);

	@Query("SELECT quantity FROM article_stock_return WHERE article_id = :id AND return_id = :returnId")
	Optional<Long> findStockReturn(@Param("id") long id, @Param("returnId") String returnId);

	@Modifying
	@Query("UPDATE article SET stock = stock + :quantity WHERE id = :id")
	void addStock(@Param("id") long id, @Param("quantity") long quantity);

	@Modifying
	@Query("INSERT INTO article_stock_return (article_id, return_id, quantity) VALUES (:id, :returnId, :quantity)")
	void recordStockReturn(@Param("id") long id, @Param("returnId") String returnId, @Param("quantity") long quantity);

}
