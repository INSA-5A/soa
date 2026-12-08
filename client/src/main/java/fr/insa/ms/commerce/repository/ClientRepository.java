package fr.insa.ms.commerce.repository;

import org.springframework.data.jdbc.repository.query.Modifying;
import org.springframework.data.jdbc.repository.query.Query;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.Param;

import fr.insa.ms.commerce.model.Client;

public interface ClientRepository extends CrudRepository<Client, Long> {

	@Modifying
	@Query("UPDATE client SET nom = :nom, address = :address, mail = :mail WHERE id = :id")
	void updateDetails(@Param("id") long id, @Param("nom") String nom,
			@Param("address") String address, @Param("mail") String mail);

}
