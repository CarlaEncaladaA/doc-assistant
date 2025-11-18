import { motion } from "framer-motion";

export default function ChatTransitionWrapper({ children, keyId }) {
    return (
        <motion.div
        key={keyId}
        initial={{ opacity: 0, y: 15 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: -15 }}
        transition={{ duration: 0.25, ease: "easeOut" }}
        >
        {children}
        </motion.div>
    );
}