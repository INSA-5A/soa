package fr.insa.ms.commerce.controller;

import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import fr.insa.ms.commerce.model.Client;
import fr.insa.ms.commerce.repository.ClientRepository;

@RestController
@RequestMapping("/client")
public class ClientResource {
	
	private final ClientRepository clientRepository;
	
	public ClientResource(ClientRepository clientRepository) {
		this.clientRepository = clientRepository;
	}

	@GetMapping("/{id}")
	public Client getClient(@PathVariable long id) {
		return clientRepository.findById(id).orElse(null);
	}

	@GetMapping("/exists/{id}")
	public boolean clientExists(@PathVariable long id) {
		return clientRepository.existsById(id);
	}

	@PostMapping
	public Client createClient(@RequestBody ClientInformations clientInformations) {
		return clientRepository.save(clientInformations.toClient(null));
	}
	
	@PutMapping("/{id}")
	public Client modifyClient(@RequestBody ClientInformations clientInformation, @PathVariable long id) {
		Client client = clientInformation.toClient(id);
		clientRepository.updateDetails(id, client.getNom(), client.getAddress(), client.getMail());
		return client;
	}
	
	@DeleteMapping("/{id}")
	public void deleteClient(@PathVariable long id) {
		clientRepository.deleteById(id);
	}

	public static class ClientInformations {
		
		private String name;
		private String address;
		private String mail;

		public String getName() {
			return name;
		}

		public void setName(String name) {
			this.name = name;
		}

		public String getAddress() {
			return address;
		}

		public void setAddress(String address) {
			this.address = address;
		}

		public String getMail() {
			return mail;
		}

		public void setMail(String mail) {
			this.mail = mail;
		}
		
		public Client toClient(Long id) {
			return new Client(id, name, address, mail);
		}

	}

}
