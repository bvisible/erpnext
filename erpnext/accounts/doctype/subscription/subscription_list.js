frappe.listview_settings["Subscription"] = {
	get_indicator: function (doc) {
		if (doc.status === "Trialing") {
			return [__("Trialing", null, "Subscription"), "green"];
		} else if (doc.status === "Active") {
			return [__("Active", null, "Subscription"), "green"];
		} else if (doc.status === "Completed") {
			return [__("Completed", null, "Subscription"), "green"];
			// //// Neoffice — ERPNext 16 calls this state « Grace Period »; upstream kept the old name here, and it lost its colour
		} else if (doc.status === "Grace Period") {
			return [__("Grace Period"), "orange"];
		} else if (doc.status === "Unpaid") {
			return [__("Unpaid", null, "Subscription"), "red"];
		} else if (doc.status === "Cancelled") {
			return [__("Cancelled", null, "Subscription"), "gray"];
		}
	},
};
