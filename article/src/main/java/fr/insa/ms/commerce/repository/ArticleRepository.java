package fr.insa.ms.commerce.repository;

import org.springframework.data.jdbc.repository.query.Modifying;
import org.springframework.data.jdbc.repository.query.Query;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.Param;

import fr.insa.ms.commerce.model.Article;

public interface ArticleRepository extends CrudRepository<Article, Long> {

	@Modifying
	@Query("UPDATE article SET nom = :nom WHERE id = :id")
	void updateName(@Param("id") long id, @Param("nom") String nom);

}
