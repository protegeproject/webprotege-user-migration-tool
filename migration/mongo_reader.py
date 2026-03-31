import logging
from pymongo import MongoClient

logger = logging.getLogger(__name__)


class MongoReader:
    """Cursor-based batch reader for MongoDB Users collection, sorted by _id for resume."""

    def __init__(self, config: dict):
        self.uri = config["uri"]
        self.database = config["database"]
        self.collection = config["collection"]
        self.batch_size = config.get("batch_size", 500)
        self._client = None

    def connect(self):
        self._client = MongoClient(self.uri)
        db = self._client[self.database]
        self._collection = db[self.collection]
        logger.info(
            "Connected to MongoDB: %s.%s", self.database, self.collection
        )

    def close(self):
        if self._client:
            self._client.close()

    def get_total_count(self) -> int:
        return self._collection.count_documents({})

    def iter_batches(self, resume_after_id: str | None = None):
        """
        Yield batches of user documents, sorted by _id.
        If resume_after_id is set, skip all documents up to and including that _id.
        """
        query = {}
        if resume_after_id is not None:
            query = {"_id": {"$gt": resume_after_id}}
            logger.info("Resuming after _id: %s", resume_after_id)

        cursor = (
            self._collection.find(query)
            .sort("_id", 1)
            .batch_size(self.batch_size)
        )

        batch = []
        for doc in cursor:
            batch.append(doc)
            if len(batch) >= self.batch_size:
                yield batch
                batch = []

        if batch:
            yield batch

    def get_project_counts(self) -> dict[str, int]:
        """
        Count distinct projects per username from RoleAssignments.
        Returns {username: project_count}.
        """
        db = self._client[self.database]
        pipeline = [
            {"$group": {"_id": "$userName", "count": {"$addToSet": "$projectId"}}},
            {"$project": {"_id": 1, "count": {"$size": "$count"}}},
        ]
        result = {}
        for doc in db["RoleAssignments"].aggregate(pipeline):
            result[doc["_id"]] = doc["count"]
        logger.info("Loaded project counts for %d users", len(result))
        return result

    def get_all_emails(self) -> dict[str, list[str]]:
        """
        Build a mapping of email → list of _ids for duplicate detection.
        Only includes emails that appear more than once.
        """
        pipeline = [
            {"$match": {"emailAddress": {"$ne": "", "$exists": True}}},
            {"$group": {"_id": {"$toLower": "$emailAddress"}, "users": {"$push": "$_id"}}},
            {"$match": {"users.1": {"$exists": True}}},
        ]
        result = {}
        for doc in self._collection.aggregate(pipeline):
            result[doc["_id"]] = sorted(doc["users"])
        logger.info("Found %d duplicate email groups", len(result))
        return result
